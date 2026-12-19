from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_active_user, get_db
from app.models.quiz import Quiz, QuizResult
from app.models.user import User
from app.schemas.quiz import QuizResponse, QuizResultResponse, QuizSubmitRequest
from app.services.learning_service import learning_service
from app.utils.exceptions import EntityNotFoundException

router = APIRouter(prefix="/quiz", tags=["ISL Quizzes & Assessments"])


@router.get("/lesson/{lesson_id}", response_model=QuizResponse)
def get_quiz_for_lesson(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    """Retrieves quiz assessment questions for a specific curriculum lesson."""
    quiz = db.query(Quiz).filter(Quiz.lesson_id == lesson_id).first()
    if not quiz:
        # Generate on-the-fly standard comprehension quiz
        quiz = Quiz(
            lesson_id=lesson_id,
            title=f"Lesson {lesson_id} ISL Knowledge Check",
            total_questions=3,
            passing_score=70.0,
            questions_json=[
                {
                    "id": 1,
                    "question": "What is the primary orientation of the palm for this gesture?",
                    "options": ["Facing upward", "Facing toward signer", "Facing listener", "Closed downward"],
                    "correct_option_index": 2
                },
                {
                    "id": 2,
                    "question": "Is this a one-handed or two-handed ISL sign?",
                    "options": ["One-handed", "Two-handed", "Facial marker only"],
                    "correct_option_index": 1
                }
            ]
        )
        db.add(quiz)
        db.commit()
        db.refresh(quiz)

    return QuizResponse(
        id=quiz.id,
        lesson_id=quiz.lesson_id,
        title=quiz.title,
        total_questions=quiz.total_questions,
        passing_score=quiz.passing_score,
        questions=quiz.questions_json
    )


@router.post("/{quiz_id}/submit", response_model=QuizResultResponse, status_code=status.HTTP_201_CREATED)
def submit_quiz(
    quiz_id: int,
    req: QuizSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Submits answers for evaluation, stores score, and determines pass/fail status."""
    result = learning_service.submit_quiz_answers(db, quiz_id, current_user.id, req)
    return result


@router.get("/results/me", response_model=List[QuizResultResponse])
def get_my_quiz_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves past quiz assessment results for the authenticated user."""
    results = db.query(QuizResult).filter(
        QuizResult.user_id == current_user.id
    ).order_by(QuizResult.attempted_at.desc()).all()
    return results
