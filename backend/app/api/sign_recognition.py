from typing import Any, Dict, Optional
from app.core.config import settings
from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.api.deps import get_optional_user_id
from app.database.session import SessionLocal
from app.core.logging import logger
from app.models.practice import PracticeAttempt
from app.schemas.sign_recognition import (
    ClearSequenceResponse,
    ExtendedSignPredictResponse,
    FinalizeSequenceResponse,
    PredictAlphabetResponse,
    PredictFrameRequest,
    PredictSequenceRequest,
    PredictSequenceResponse,
    PredictSignRequest,
    PredictSignResponse,
    PredictSignSuccessResponse,
    SignModelStatusResponse,
)
from app.services.alphabet_service import alphabet_service
from app.services.sequence_service import sequence_service
from app.utils.landmark_extractor import landmark_extractor
from app.services.sign_service import ISL_VOCABULARY, sign_service

router = APIRouter(tags=["Sign Recognition Engine"])


@router.post(
    "/predict-sign",
    response_model=PredictSignResponse,
    status_code=status.HTTP_200_OK,
    summary="Predict sign from one-hand or two-hand MediaPipe landmarks",
    response_description="Recognized sign with confidence score (>= 0.70), or retry message if confidence < 0.70",
)
def predict_sign_endpoint(
    req: PredictSignRequest,
    background: BackgroundTasks,
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    """
    Receives 21 MediaPipe 3D landmarks per hand (one or both hands).
    Logs successful attempts to `practice_attempts` when authenticated.
    """
    result = sign_service.predict_sign_simple(req)

    if user_id and isinstance(result, PredictSignSuccessResponse):
        background.add_task(_save_attempt, user_id, result.sign, result.confidence)

    return result


@router.post(
    "/predict-frame",
    response_model=PredictSignResponse,
    status_code=status.HTTP_200_OK,
    summary="Extract two-hand landmarks and predict sign from camera image frame",
    response_description="Decodes frame via OpenCV, extracts up to 2 hands via MediaPipe, and predicts sign",
)
def predict_frame_endpoint(
    req: PredictFrameRequest,
    background: BackgroundTasks,
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    """
    Receives a base64 encoded camera image frame, extracts real Left & Right hand
    landmarks via MediaPipe (never fabricated), and predicts the ISL sign.
    """
    result = sign_service.predict_frame(req)

    if user_id and isinstance(result, PredictSignSuccessResponse):
        background.add_task(_save_attempt, user_id, result.sign, result.confidence)

    return result


def _save_attempt(user_id: int, sign: str, confidence: float) -> None:
    """Best-effort practice-attempt save. Runs AFTER the response is sent, in its own session: recognition never waits for, or fails
    because of, the database (Supabase DNS/network problems used to turn every streamed frame into a 500)."""
    db = None
    try:
        db = SessionLocal()
        db.add(PracticeAttempt(user_id=user_id, sign_name=sign, confidence_score=confidence))
        db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Practice attempt not saved (recognition result was still returned): {type(exc).__name__}")
        if db is not None:
            try:
                db.rollback()
            except Exception:  # noqa: BLE001
                pass
    finally:
        if db is not None:
            db.close()


def _record_attempt(background: BackgroundTasks, user_id: Optional[int], res: Dict[str, Any]) -> None:
    if user_id and res.get("status") == "recognized":
        background.add_task(_save_attempt, user_id, res["sign"], res["confidence"])


@router.post(
    "/predict-alphabet",
    response_model=PredictAlphabetResponse,
    status_code=status.HTTP_200_OK,
    summary="Recognise an ISL alphabet letter (A-Z) or digit (1-10) from hand landmarks",
)
def predict_alphabet_endpoint(
    req: PredictSignRequest,
    background: BackgroundTasks,
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    """Same landmark input formats as /predict-sign. Returns the best letter/digit with top candidates; answers below the confidence threshold are reported as `low_confidence`."""
    left, right, _ = sign_service.parse_two_hand_inputs(landmarks=req.landmarks, left_hand=req.left_hand, right_hand=req.right_hand, hands=req.hands)
    res = alphabet_service.predict(left, right, aspect=req.aspect) if req.aspect else alphabet_service.predict(left, right)
    _record_attempt(background, user_id, res)
    return res


@router.post(
    "/predict-alphabet-frame",
    response_model=PredictAlphabetResponse,
    status_code=status.HTTP_200_OK,
    summary="Recognise an ISL alphabet letter or digit from a camera frame (base64 image)",
)
def predict_alphabet_frame_endpoint(
    req: PredictFrameRequest,
    background: BackgroundTasks,
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    img = landmark_extractor.decode_base64_image(req.image_base64)
    if img is None:
        return {"status": "unable_to_recognize", "message": "Unable to decode camera frame. Please retry."}
    extraction = landmark_extractor.extract_two_hands(img)
    if not extraction.detected:
        return {"status": "no_hand", "message": "No hand detected in frame. Hold one or both hands inside the zone."}
    h, w = img.shape[:2]
    res = alphabet_service.predict(extraction.left_hand, extraction.right_hand, aspect=float(w) / float(h))
    _record_attempt(background, user_id, res)
    return res


@router.post(
    "/predict-sequence",
    response_model=PredictSequenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Continuous two-hand ISL sequence recognition & sentence decoding",
    response_description="Maintains rolling frame buffer, smooths predictions, prevents duplicates, and decodes ISL sentence",
)
def predict_sequence_endpoint(
    req: PredictSequenceRequest,
    background: BackgroundTasks,
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    result = sequence_service.predict_sequence(req)

    if user_id and result.new_token_emitted and result.sign and result.confidence:
        background.add_task(_save_attempt, user_id, result.sign, result.confidence)

    return result


@router.post(
    "/sign-recognition/session/{session_id}/clear",
    response_model=ClearSequenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear continuous recognition buffer and accumulated sentence for a session",
)
def clear_sequence_session(session_id: str):
    return sequence_service.clear_session(session_id)


@router.post(
    "/sign-recognition/session/{session_id}/finalize",
    response_model=FinalizeSequenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Finalize accumulated ISL sentence for a session and reset buffer",
)
def finalize_sequence_session(session_id: str):
    return sequence_service.finalize_session(session_id)


@router.get(
    "/sign-recognition/status",
    response_model=SignModelStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Sign Recognition Engine Status",
)
def get_engine_status():
    return sign_service.get_status()


@router.get(
    "/sign-recognition/vocabulary",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="List all recognized Indian Sign Language vocabulary",
)
def get_supported_vocabulary():
    return {
        "count": len(ISL_VOCABULARY),
        "vocabulary": ISL_VOCABULARY,
    }


@router.post(
    "/sign-recognition/predict-extended",
    response_model=ExtendedSignPredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Extended two-hand gesture inference with gloss and latency metrics",
)
def predict_sign_extended(req: PredictSignRequest):
    return sign_service.predict_extended(req)


# ---------------- Teach mode: personal word model (local, single device) ----------------
# Samples are recorded through /predict-sequence with `teach_label` (word mode). These routes list them, train, and reset.

@router.get("/sign-recognition/teach", response_model=Dict[str, Any], summary="Teach mode: samples per word, personal model and training status")
def teach_status():
    from app.services.personalize_service import personalize_service
    return personalize_service.summary()


@router.post("/sign-recognition/teach/train", response_model=Dict[str, Any], summary="Teach mode: fine-tune the word model on your samples (runs in the background)")
def teach_train():
    from app.services.personalize_service import personalize_service
    return personalize_service.start_training()


@router.post("/sign-recognition/teach/reset-model", response_model=Dict[str, Any], summary="Teach mode: go back to the original word model (samples are kept)")
def teach_reset_model():
    from app.services.personalize_service import personalize_service
    return personalize_service.reset_model()


@router.delete("/sign-recognition/teach/samples/{word}", response_model=Dict[str, Any], summary="Teach mode: delete your samples of one word")
def teach_delete_word(word: str):
    from app.services.personalize_service import personalize_service
    n = personalize_service.delete_word(word)
    return {"deleted": n, **personalize_service.summary()}


# ---------------- Sentences mode: whole-sentence model (closed set) ----------------
@router.get("/sign-recognition/sentences", response_model=Dict[str, Any], summary="Sentences mode: the sentences the sentence model can recognise")
def sentence_list():
    from app.services.sentence_model_service import sentence_model
    m = {}
    if sentence_model.is_ready():
        try:
            import torch
            meta = torch.load(sentence_model.loaded_path, map_location="cpu", weights_only=False).get("metrics") or {}
            m = (meta.get("evaluation_4fold") or {}).get(meta.get("final_arm"), {})
        except Exception:  # noqa: BLE001
            m = {}
    return {"loaded": sentence_model.is_ready(), "sentences": sentence_model.sentences(), "count": len(sentence_model.classes), "evaluation_4fold": m,
            "confidence_threshold": settings.SENTENCE_CONFIDENCE}
