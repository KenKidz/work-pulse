from app.shared.errors import WorkPulseError


class DocumentTypeNotAllowedError(WorkPulseError):
    status_code = 422
    code = "document_type_not_allowed"

    def __init__(self) -> None:
        super().__init__("Document type is not allowed")


class DocumentTooLargeError(WorkPulseError):
    status_code = 422
    code = "document_too_large"

    def __init__(self) -> None:
        super().__init__("Document exceeds the size limit")


class DocumentUploadNotCompletedError(WorkPulseError):
    status_code = 409
    code = "document_upload_not_completed"

    def __init__(self) -> None:
        super().__init__("Document upload is not completed")


class DocumentNotFoundError(WorkPulseError):
    status_code = 404
    code = "document_not_found"

    def __init__(self) -> None:
        super().__init__("Document not found")


class EmployeeNotFoundError(WorkPulseError):
    status_code = 404
    code = "employee_not_found"

    def __init__(self) -> None:
        super().__init__("Employee not found")
