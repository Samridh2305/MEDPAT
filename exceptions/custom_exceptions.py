
class AppException(Exception):
    status_code = 500
    detail = "Application error"

    def __init__(self, detail: str | None = None):
        if detail:
            self.detail = detail


class ReportExtractionException(AppException):
    status_code = 422
    detail = "Could not extract readable text from file."


class DatabaseSaveException(AppException):
    status_code = 500
    detail = "Could not save report to database."


class ReportNotFoundException(AppException):
    status_code = 404
    detail = "Report not found."


class InvalidReportIdException(AppException):
    status_code = 400
    detail = "Invalid report ID."

class FileTooLargeException(AppException):
    status_code = 413
    detail = "This file is too large."


class UnsupportedFileException(AppException):
    status_code = 415
    detail = "This file type is not supported."


class ImageReadingUnavailableException(AppException):
    status_code = 503
    detail = (
        "Reading scans and images is not set up on this server: Tesseract is "
        "not installed. Upload a PDF with selectable text, or a text file."
    )


class NotSignedInException(AppException):
    status_code = 401
    detail = "Please sign in."


class WrongPasswordException(AppException):
    status_code = 401
    detail = "Wrong email or password."


class TooManySignInsException(AppException):
    status_code = 429
    detail = "Too many wrong passwords. Please try again in 15 minutes."


class EmailTakenException(AppException):
    status_code = 409
    detail = "There is already an account with this email. Sign in instead."
