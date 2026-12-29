import os

from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    UploadFile
)
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAIError

from common.config import settings
from common.logger_config import logger
from exceptions.custom_exceptions import AppException
from exceptions.exception_handlers import app_exception_handler
from extraction.lab_metric_extraction import process_uploaded_report
from extraction.lab_repository import LabResultRepository
from extraction.schema import LabValue
from llm.service import LLMClient, MissingAPIKeyError
from medpat.auth import CurrentUser, current_user, router as auth_router
from medpat.embeddings import EmbeddingModel
from medpat.rag import (
    load_knowledge_base,
    build_collection,
    generate_embeddings,
    index_chunks,
    answer_question,
)
from medpat.report_parser import extract_text_from_upload
from medpat.schema import (
    UploadReportResponse,
    AskQuestionRequest,
    AskQuestionResponse,
    LabResultResponse,
    LabValueResponse,
    ReportSummary,
    DiseasePredictionResponse,
    PredictionRequest,
)
from medpat.sql_report_repository import SQLReportRepository, StoredReport
from ml.services.build_features import (
    build_prediction_features,
    labs_to_features
)
from ml.services.kidney_function import assess_kidney_function
from ml.services.prediction import predict_diseases

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

app = FastAPI(
    title="MEDPAT API",
    description="RAG backend for explaining uploaded medical test reports in simple language.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(
    AppException,
    app_exception_handler,
)

app.include_router(auth_router)

chunks = load_knowledge_base()

embedding_model = EmbeddingModel()

chunk_embeddings = generate_embeddings(
    chunks,
    embedding_model,
)

collection = build_collection()

index_chunks(
    collection=collection,
    chunks=chunks,
    embeddings=chunk_embeddings,
)

llm = LLMClient()
report_repository = SQLReportRepository()
lab_result_repository = LabResultRepository()


def owned_report(
        report_id: str,
        user: CurrentUser = Depends(current_user),
) -> StoredReport:
    """Endpoint dependency: the report in the URL, if the user owns it."""
    return report_repository.get(report_id, user.user_id)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/reports",
    response_model=UploadReportResponse,
)
def upload_report(
        file: UploadFile = File(...),
        user: CurrentUser = Depends(current_user),
) -> UploadReportResponse:
    report_text = extract_text_from_upload(
        uploaded_file=file.file,
        filename=file.filename,
    )

    try:
        report = report_repository.save(
            user_id=user.user_id,
            filename=file.filename,
            text=report_text,
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    lab_values, extraction_error = extract_and_save_labs(
        report.report_id, report_text
    )

    return UploadReportResponse(
        report_id=report.report_id,
        filename=report.filename,
        extracted_values=to_lab_responses(lab_values),
        extraction_error=extraction_error,
    )


def to_lab_responses(labs) -> list[LabValueResponse]:
    return [LabValueResponse.model_validate(lab) for lab in labs]


def extract_and_save_labs(
        report_id: str,
        report_text: str,
) -> tuple[list[LabValue], str | None]:
    """Return the lab values, or none and a message for the user.

    A failure here does not fail the upload: the report text is already saved
    and can still be asked about.
    """
    # Errors other than OpenAI's can quote lab values, so only their type is
    # logged.
    try:
        lab_values = process_uploaded_report(report_text, llm).results
        lab_result_repository.save_all(
            report_id=report_id,
            lab_values=lab_values,
        )
    except MissingAPIKeyError as exc:
        logger.error("Lab extraction failed: %s", exc)
        return [], f"The lab values could not be read: {exc}"
    except OpenAIError as exc:
        logger.error("Lab extraction failed: %s: %s", type(exc).__name__, exc)
        return [], (
            "The lab values could not be read because the AI service did not "
            "respond as expected. Please try again in a few minutes."
        )
    except Exception as exc:
        logger.error("Lab extraction failed: %s", type(exc).__name__)
        return [], (
            "The lab values could not be read from this report. "
            "Please try uploading it again."
        )

    logger.info("Extracted %s lab values", len(lab_values))
    return lab_values, None


@app.get(
    "/reports",
    response_model=list[ReportSummary],
)
def list_reports(
        user: CurrentUser = Depends(current_user),
):
    return report_repository.list_for_user(user.user_id)


@app.get(
    "/reports/{report_id}",
    response_model=UploadReportResponse,
)
def open_report(
        report: StoredReport = Depends(owned_report),
):
    labs = lab_result_repository.get_by_report_id(report.report_id)

    return UploadReportResponse(
        report_id=report.report_id,
        filename=report.filename,
        extracted_values=to_lab_responses(labs),
    )


@app.delete(
    "/reports/{report_id}",
    status_code=204,
)
def delete_report(
        report: StoredReport = Depends(owned_report),
) -> None:
    report_repository.delete(report.report_id)


@app.post(
    "/questions",
    response_model=AskQuestionResponse,
)
def ask_question(
        payload: AskQuestionRequest,
        user: CurrentUser = Depends(current_user),
) -> AskQuestionResponse:
    try:
        report = report_repository.get(
            payload.report_id,
            user.user_id,
        )
        labs = lab_result_repository.get_by_report_id(
            payload.report_id
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    llm = LLMClient()

    try:
        result = answer_question(
            collection=collection,
            embedding_model=embedding_model,
            question=payload.question,
            report_text=report.text,
            lab_values=labs,
            llm=llm,
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return AskQuestionResponse(
        report_id=payload.report_id,
        question=payload.question,
        answer=result.answer,
        sources=result.sources,
    )

@app.get(
    "/reports/{report_id}/labs",
    response_model=list[LabResultResponse],
)
def get_report_labs(
    report: StoredReport = Depends(owned_report),
):
    labs = lab_result_repository.get_by_report_id(
        report.report_id
    )

    if not labs:
        raise HTTPException(
            status_code=404,
            detail="No lab values found."
        )

    return labs

@app.post(
    "/reports/{report_id}/predict",
    response_model=DiseasePredictionResponse,
)
def predict_report_diseases(
    patient: PredictionRequest,
    report: StoredReport = Depends(owned_report),
):

    labs = (
        lab_result_repository
        .get_by_report_id(
            report.report_id
        )
    )

    if not labs:
        raise HTTPException(
            status_code=404,
            detail="No lab values found."
        )

    lab_values, unusable_labs = labs_to_features(
        labs
    )

    features = (
        build_prediction_features(
            lab_values,
            **patient.model_dump(),
        )
    )

    predictions = predict_diseases(
        features
    )

    return DiseasePredictionResponse(
        **predictions,
        kidney=assess_kidney_function(
            lab_values,
            age=patient.age,
            sex=patient.sex,
        ),
        unusable_labs=unusable_labs,
    )