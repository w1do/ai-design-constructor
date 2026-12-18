import asyncio
from pathlib import Path, PurePosixPath
from uuid import UUID

from app.core.errors import AppError, ErrorCode


class StoragePathError(ValueError):
    pass


def _safe_key(workspace_id: UUID, key: str) -> PurePosixPath:
    if not key or key.startswith("/") or "\\" in key or "\x00" in key:
        raise StoragePathError("Некорректный ключ хранилища")
    pure = PurePosixPath(key)
    if any(part in {"", ".", ".."} for part in pure.parts):
        raise StoragePathError("Ключ выходит за пределы хранилища")
    full = PurePosixPath("workspaces", str(workspace_id)) / pure
    if str(full) != f"workspaces/{workspace_id}/{key}":
        raise StoragePathError("Ключ выходит за пределы workspace")
    return full


class LocalFileStorage:
    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    def _resolve(self, storage_key: str) -> Path:
        pure = PurePosixPath(storage_key)
        if (
            not storage_key
            or storage_key.startswith("/")
            or "\\" in storage_key
            or "\x00" in storage_key
            or any(part in {"", ".", ".."} for part in pure.parts)
        ):
            raise StoragePathError("Некорректный ключ хранилища")
        root = self._root.resolve()
        target = self._root.joinpath(*pure.parts)
        if not target.resolve().is_relative_to(root):
            raise StoragePathError("Ключ выходит за пределы хранилища")
        return target

    def _write(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.tmp")
        temporary.write_bytes(data)
        temporary.replace(path)

    async def save(self, workspace_id: UUID, key: str, data: bytes) -> str:
        full = _safe_key(workspace_id, key)
        target = self._resolve(str(full))
        await asyncio.to_thread(self._write, target, data)
        return str(full)

    async def load(self, workspace_id: UUID, storage_key: str) -> bytes:
        prefix = f"workspaces/{workspace_id}/"
        if not storage_key.startswith(prefix):
            raise StoragePathError("Ключ принадлежит другому workspace")
        target = self._resolve(storage_key)
        if not target.is_file():
            raise AppError(ErrorCode.NOT_FOUND, "Файл не найден")
        return await asyncio.to_thread(target.read_bytes)

    async def delete(self, workspace_id: UUID, storage_key: str) -> None:
        prefix = f"workspaces/{workspace_id}/"
        if not storage_key.startswith(prefix):
            raise StoragePathError("Ключ принадлежит другому workspace")
        target = self._resolve(storage_key)
        if target.is_file():
            await asyncio.to_thread(target.unlink)
