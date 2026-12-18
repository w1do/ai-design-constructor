from app.core.container import Container
from app.core.contracts import LlmPort
from app.core.errors import AppError, ErrorCode
from app.modules.pipeline.llm import LlmError
from app.modules.pipeline.schemas import LlmCheckResponse


class LlmCheckService:
    def __init__(self, container: Container) -> None:
        self._container = container

    async def check(self) -> LlmCheckResponse:
        llm: LlmPort = self._container.resolve(LlmPort)
        try:
            await llm.check_connection()
        except LlmError as exc:
            code = (
                ErrorCode.LLM_NOT_CONFIGURED
                if exc.code == "llm_not_configured"
                else ErrorCode.LLM_UNAVAILABLE
            )
            raise AppError(code, exc.message) from exc
        settings = self._container.settings
        return LlmCheckResponse(
            ok=True,
            model=settings.llm.model,
            base_url=settings.llm.base_url,
            timeout_seconds=settings.llm.timeout_seconds,
        )
