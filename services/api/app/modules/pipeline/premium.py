"""Ассеты и авточек-лист премиального визуала в пайплайне генерации."""

from collections.abc import Awaitable, Callable, Collection
from typing import Any

from uiforge_design_system import (
    AssetRef,
    AutofixAction,
    ChecklistReport,
    ComponentSpec,
    ComponentVisual,
    Defect,
    DesignSystemSpec,
    autofix_spec_actions,
    category_of,
    run_checklist,
)

from app.modules.pipeline.assets import (
    AssetBundle,
    AssetComponent,
    AssetResult,
    AssetsSearchClient,
    DegradationRecord,
    fetch_assets_for_components,
)

ChecklistRegenerator = Callable[
    [DesignSystemSpec, list[Defect]], Awaitable[DesignSystemSpec | None]
]

_ID_LIMIT = 200
_URL_LIMIT = 2000
_ALT_LIMIT = 500
_REASON_LIMIT = 500


def _clip(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]


def _asset_ref(result: AssetResult) -> AssetRef:
    return AssetRef(
        id=_clip(result.id, _ID_LIMIT) or "asset",
        url=_clip(result.url, _URL_LIMIT) if result.url else None,
        source=result.source,
        type=result.type,
        alt=_clip(result.alt, _ALT_LIMIT),
        fallback_reason=_clip(result.fallback_reason, _REASON_LIMIT),
    )


def _is_css_gradient(url: str) -> bool:
    lowered = url.strip().lower()
    return lowered.startswith(("linear-gradient(", "radial-gradient(", "conic-gradient("))


def _asset_components(spec: DesignSystemSpec) -> list[AssetComponent]:
    components: list[AssetComponent] = []
    for component in spec.components:
        try:
            category: str | None = category_of(component.name)
        except ValueError:
            category = None
        components.append(AssetComponent(name=component.name, category=category))
    return components


async def fetch_spec_assets(
    spec: DesignSystemSpec,
    client: AssetsSearchClient | None,
    *,
    timeout_s: float = 20.0,
    trusted_hosts: Collection[str] = (),
) -> AssetBundle:
    """Запросить ассеты по компонентам спеки; ошибки никогда не роняют генерацию."""
    components = _asset_components(spec)
    try:
        return await fetch_assets_for_components(
            components,
            client,
            timeout_s=timeout_s,
            trusted_hosts=trusted_hosts,
        )
    except Exception:
        bundle = await fetch_assets_for_components(
            components,
            None,
            timeout_s=timeout_s,
            trusted_hosts=trusted_hosts,
        )
        degraded = [
            record.model_copy(update={"reason": "mcp_unavailable"})
            for record in bundle.report.degraded
        ]
        report = bundle.report.model_copy(update={"degraded": degraded, "mcp_available": False})
        return bundle.model_copy(update={"report": report})


def _apply_component_assets(component: ComponentSpec, results: list[AssetResult]) -> ComponentSpec:
    if not results:
        return component
    assets = list(component.assets)
    known = {asset.id for asset in assets}
    for result in results:
        ref = _asset_ref(result)
        if ref.id not in known:
            assets.append(ref)
            known.add(ref.id)
    visual = component.visual or ComponentVisual()
    updates: dict[str, Any] = {}
    if visual.icon is None:
        icon = next((result for result in results if result.type == "icon"), None)
        if icon is not None:
            updates["icon"] = _asset_ref(icon)
    if visual.background is None:
        background = next(
            (result for result in results if result.type in {"background", "gradient"}),
            None,
        )
        if background is not None:
            if background.source != "media-assets" and _is_css_gradient(background.url):
                updates["background"] = background.url
            else:
                updates["background"] = _asset_ref(background)
    if updates:
        visual = visual.model_copy(update=updates)
    return component.model_copy(update={"assets": assets, "visual": visual})


def _is_external_url(value: str) -> bool:
    lowered = value.strip().lower()
    return lowered.startswith(("http://", "https://"))


def _verified_assets(bundle: AssetBundle) -> tuple[set[str], set[str]]:
    urls: set[str] = set()
    ids: set[str] = set()
    for results in bundle.components.values():
        for result in results:
            if result.source != "media-assets":
                continue
            if result.url:
                urls.add(result.url)
            if result.id:
                ids.add(result.id)
    return urls, ids


def _asset_is_unverified(ref: AssetRef, urls: set[str], ids: set[str]) -> bool:
    if ref.source == "media-assets":
        return not ((ref.url or "") in urls or ref.id in ids)
    return bool(ref.url and _is_external_url(ref.url) and ref.url not in urls)


def _mark_unverified(
    bundle: AssetBundle,
    component: str,
    kind: str,
    fallback: str,
) -> None:
    record = DegradationRecord(
        component=component,
        kind=kind,
        reason="unverified_llm_asset",
        fallback=fallback,
    )
    degraded = bundle.report.degraded
    if any(existing.model_dump() == record.model_dump() for existing in degraded):
        return
    bundle.report = bundle.report.model_copy(update={"degraded": [*degraded, record]})


def _sanitize_component(
    component: ComponentSpec,
    bundle: AssetBundle,
    urls: set[str],
    ids: set[str],
) -> ComponentSpec:
    assets: list[AssetRef] = []
    for asset in component.assets:
        if _asset_is_unverified(asset, urls, ids):
            _mark_unverified(
                bundle,
                component.name,
                asset.type,
                asset.id or asset.url or "removed",
            )
            continue
        assets.append(asset)
    visual = component.visual
    if visual is not None:
        updates: dict[str, Any] = {}
        if visual.icon is not None and _asset_is_unverified(visual.icon, urls, ids):
            _mark_unverified(
                bundle,
                component.name,
                "icon",
                visual.icon.id or visual.icon.url or "removed",
            )
            updates["icon"] = None
        background = visual.background
        if isinstance(background, AssetRef):
            if _asset_is_unverified(background, urls, ids):
                _mark_unverified(
                    bundle,
                    component.name,
                    background.type,
                    background.id or background.url or "removed",
                )
                updates["background"] = None
        elif (
            isinstance(background, str) and _is_external_url(background) and background not in urls
        ):
            _mark_unverified(bundle, component.name, "background", background)
            updates["background"] = None
        if updates:
            visual = visual.model_copy(update=updates)
    if assets == list(component.assets) and visual == component.visual:
        return component
    return component.model_copy(update={"assets": assets, "visual": visual})


def apply_assets(spec: DesignSystemSpec, bundle: AssetBundle) -> DesignSystemSpec:
    """Влить полученные ассеты в компоненты спеки и заполнить пустые visual-поля."""
    urls, ids = _verified_assets(bundle)
    components = [
        _apply_component_assets(
            _sanitize_component(component, bundle, urls, ids),
            bundle.components.get(component.name, []),
        )
        for component in spec.components
    ]
    return spec.model_copy(update={"components": components})


async def run_checklist_cycle(
    spec: DesignSystemSpec,
    regenerate: ChecklistRegenerator,
    *,
    max_iterations: int = 2,
    pass_score: float = 1.0,
) -> tuple[DesignSystemSpec, ChecklistReport]:
    """Прогон чек-листа с автофиксом, ограниченной повторной генерацией и лучшим вариантом."""
    if max_iterations < 0:
        raise ValueError("max_iterations не может быть отрицательным")
    fixed_spec, actions = autofix_spec_actions(spec)
    autofixed: list[AutofixAction] = list(actions)
    best_spec = fixed_spec
    best_report = run_checklist(fixed_spec, pass_score=pass_score)
    iterations = 0
    while not best_report.passed and iterations < max_iterations:
        defects = [defect for item in best_report.components for defect in item.defects]
        if not defects:
            break
        candidate = await regenerate(best_spec, defects)
        iterations += 1
        if candidate is None:
            break
        fixed_candidate, candidate_actions = autofix_spec_actions(candidate)
        autofixed.extend(candidate_actions)
        candidate_report = run_checklist(fixed_candidate, pass_score=pass_score)
        if candidate_report.score > best_report.score or (
            candidate_report.passed and not best_report.passed
        ):
            best_spec = fixed_candidate
            best_report = candidate_report
    final_spec, final_actions = autofix_spec_actions(best_spec)
    if final_actions:
        autofixed.extend(final_actions)
        best_spec = final_spec
        best_report = run_checklist(final_spec, pass_score=pass_score)
    if not best_report.passed:
        updated = [
            item.model_copy(update={"needs_manual_work": True}) if not item.passed else item
            for item in best_report.components
        ]
        best_report = best_report.model_copy(update={"components": updated})
    best_report = best_report.model_copy(update={"autofixed": autofixed})
    return best_spec, best_report
