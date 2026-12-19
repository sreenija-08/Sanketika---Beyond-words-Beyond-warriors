"""Database initialization and seeding script for Sanketika backend foundation."""
import os
import sys

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.orm import Session
from app.core.logging import logger
from app.core.security import get_password_hash
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.conversation import ConversationHistory
from app.models.lesson import Lesson
from app.models.practice import PracticeAttempt
from app.models.progress import LearningProgress
from app.models.quiz import QuizResult
from app.models.user import User


def init_database():
    """Initializes tables and seeds default test data."""
    logger.info("Initializing database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Tables created or verified successfully.")

    db: Session = SessionLocal()
    try:
        # 1. Seed Default User
        admin_email = "admin@sanketika.ai"
        user = db.query(User).filter(User.email == admin_email).first()
        if not user:
            user = User(
                name="Sanketika Administrator",
                email=admin_email,
                password_hash=get_password_hash("Admin@Sanketika2026")
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info("Seeded user: admin@sanketika.ai")

        # 2. Seed Default Lessons
        if db.query(Lesson).count() == 0:
            sample_lessons = [
                Lesson(
                    title="Basic Healthcare Signs",
                    description="Learn essential medical signs for hospital desks (Doctor, Hospital, Medicine).",
                    category="healthcare",
                    video_url="https://assets.sanketika.ai/lessons/healthcare_01.mp4"
                ),
                Lesson(
                    title="Emergency Signs",
                    description="Signs for rapid communication during urgent distress situations (Help, Police, Fire).",
                    category="emergency",
                    video_url="https://assets.sanketika.ai/lessons/emergency_01.mp4"
                ),
                Lesson(
                    title="Public Transit & Travel",
                    description="Navigating railways and metro hubs (Train, Platform, Ticket).",
                    category="transit",
                    video_url="https://assets.sanketika.ai/lessons/transit_01.mp4"
                )
            ]
            db.add_all(sample_lessons)
            db.commit()
            logger.info(f"Seeded {len(sample_lessons)} curriculum lessons.")

        # 3. Seed Default Progress
        lesson = db.query(Lesson).first()
        if lesson and db.query(LearningProgress).filter(LearningProgress.user_id == user.id).count() == 0:
            progress = LearningProgress(
                user_id=user.id,
                lesson_id=lesson.id,
                completion_percentage=85.0,
                completed=False
            )
            db.add(progress)
            db.commit()
            logger.info("Seeded learning progress entry.")

        # 4. Seed Default Quiz Result
        if db.query(QuizResult).filter(QuizResult.user_id == user.id).count() == 0:
            quiz = QuizResult(
                user_id=user.id,
                quiz_score=4.0,
                total_questions=5
            )
            db.add(quiz)
            db.commit()
            logger.info("Seeded quiz result entry.")

        # 5. Seed Default Conversation
        if db.query(ConversationHistory).filter(ConversationHistory.user_id == user.id).count() == 0:
            msg = ConversationHistory(
                user_id=user.id,
                sender_type="deaf_user",
                message="Where is the Outpatient Department (OPD)?",
                source_type="sign"
            )
            db.add(msg)
            db.commit()
            logger.info("Seeded conversation history message.")

        # 6. Seed Default Practice Attempt
        if db.query(PracticeAttempt).filter(PracticeAttempt.user_id == user.id).count() == 0:
            attempt = PracticeAttempt(
                user_id=user.id,
                sign_name="Doctor",
                confidence_score=0.94
            )
            db.add(attempt)
            db.commit()
            logger.info("Seeded practice attempt log.")

        logger.info("Database seeding finished successfully.")
    except Exception as e:
        logger.error(f"Error during seeding: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
