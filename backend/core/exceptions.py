
class AppError(Exception):
    def __init__(self, message: str, detail: str | None = None, status_code: int = 500):
        self.message = message
        self.detail = detail
        self.status_code = status_code
        super().__init__(self.message)


class DocumentProcessingError(AppError):

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message, detail, status_code=422)


class DocumentNotFoundError(AppError):

    def __init__(self, document_id: str):
        super().__init__(
            message=f"Document not found: {document_id}",
            status_code=404,
        )


class RetrievalError(AppError):

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message, detail, status_code=500)


class DraftGenerationError(AppError):

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message, detail, status_code=500)


class DraftNotFoundError(AppError):

    def __init__(self, draft_id: str):
        super().__init__(
            message=f"Draft not found: {draft_id}",
            status_code=404,
        )


class EditAnalysisError(AppError):

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message, detail, status_code=500)


class JobNotFoundError(AppError):

    def __init__(self, job_id: str):
        super().__init__(
            message=f"Job not found: {job_id}",
            status_code=404,
        )
