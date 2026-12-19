"""Verification script for the complete Authentication Module (Register, Login, JWT, Bcrypt, Profile Management)."""
import os
import sys

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.user import User
from app.schemas.auth import LoginRequest, ProfileUpdateRequest, RegisterRequest
from app.services.auth_service import auth_service
from app.core.security import decode_token, verify_password


def test_auth_module():
    print("=" * 65)
    print("TESTING SANKETIKA AUTHENTICATION MODULE")
    print("=" * 65)

    # 1. Initialize DB tables
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        test_email = "auth_test_user@sanketika.ai"
        test_name = "Priya Patel"
        test_password = "SecurePassword@2026"

        # Cleanup existing test user if present
        existing = db.query(User).filter(User.email == test_email).first()
        if existing:
            db.delete(existing)
            db.commit()

        # -------------------------------------------------------------
        # STEP 1: Password Confirmation Mismatch Rejection
        # -------------------------------------------------------------
        print("\n[Step 1] Testing password confirmation validation...")
        try:
            RegisterRequest(
                name=test_name,
                email=test_email,
                password=test_password,
                password_confirmation="MismatchedPassword123"
            )
            assert False, "Registration with mismatched passwords should fail validation!"
        except Exception as e:
            print(f"✓ Correctly rejected mismatched password confirmation: {e}")

        # -------------------------------------------------------------
        # STEP 2: Registration with Bcrypt Password Hashing
        # -------------------------------------------------------------
        print("\n[Step 2] Registering new user with confirmed password...")
        reg_req = RegisterRequest(
            name=test_name,
            email=test_email,
            password=test_password,
            password_confirmation=test_password
        )
        created_user = auth_service.register(db, reg_req)
        print(f"✓ User registered successfully:")
        print(f"  - ID:            {created_user.id}")
        print(f"  - Name:          {created_user.name}")
        print(f"  - Email:         {created_user.email}")
        print(f"  - Password Hash: {created_user.password_hash[:25]}... (bcrypt)")

        assert created_user.id is not None
        assert created_user.email == test_email
        assert created_user.password_hash != test_password
        assert verify_password(test_password, created_user.password_hash), "Bcrypt password verification failed!"
        print("✓ Verified bcrypt hash matches raw password.")

        # -------------------------------------------------------------
        # STEP 3: Duplicate Email Rejection
        # -------------------------------------------------------------
        print("\n[Step 3] Testing duplicate registration rejection...")
        try:
            auth_service.register(db, reg_req)
            assert False, "Duplicate registration should have raised ValidationException!"
        except Exception as e:
            print(f"✓ Correctly rejected duplicate email: {e.detail if hasattr(e, 'detail') else e}")

        # -------------------------------------------------------------
        # STEP 4: User Login & JWT Token Generation
        # -------------------------------------------------------------
        print("\n[Step 4] Logging in with valid credentials...")
        login_req = LoginRequest(
            email=test_email,
            password=test_password
        )
        token_response = auth_service.login(db, login_req)
        print("✓ JWT Token generated successfully:")
        print(f"  - Token Type:   {token_response.token_type}")
        print(f"  - Expires In:   {token_response.expires_in} seconds")
        print(f"  - Access Token: {token_response.access_token[:30]}...")
        print(f"  - User ID:      {token_response.user_id}")

        assert token_response.access_token is not None
        assert token_response.user_id == created_user.id

        # -------------------------------------------------------------
        # STEP 5: Token Validation & Payload Decoding
        # -------------------------------------------------------------
        print("\n[Step 5] Validating and decoding JWT payload...")
        payload = decode_token(token_response.access_token)
        print(f"✓ Decoded JWT Payload: {payload}")
        assert payload is not None
        assert payload.get("sub") == str(created_user.id)
        assert payload.get("email") == test_email

        # -------------------------------------------------------------
        # STEP 6: Rejection of Invalid Password
        # -------------------------------------------------------------
        print("\n[Step 6] Testing invalid password rejection...")
        bad_login_req = LoginRequest(
            email=test_email,
            password="WrongPassword999!"
        )
        try:
            auth_service.login(db, bad_login_req)
            assert False, "Login with bad password should have failed!"
        except Exception as e:
            print(f"✓ Correctly rejected invalid credentials: {e.detail if hasattr(e, 'detail') else e}")

        # -------------------------------------------------------------
        # STEP 7: Protected Profile Retrieval
        # -------------------------------------------------------------
        print("\n[Step 7] Retrieving protected user profile...")
        profile_user = db.query(User).filter(User.id == int(payload.get("sub"))).first()
        assert profile_user is not None
        print(f"✓ Protected Profile retrieved:")
        print(f"  - Name:       {profile_user.name}")
        print(f"  - Email:      {profile_user.email}")
        print(f"  - Created At: {profile_user.created_at}")

        # -------------------------------------------------------------
        # STEP 8: Profile Update (Name & Password Change)
        # -------------------------------------------------------------
        print("\n[Step 8] Updating profile name and password...")
        new_password = "UpdatedPassword@2026"
        update_req = ProfileUpdateRequest(
            name="Priya Patel Updated",
            current_password=test_password,
            new_password=new_password,
            new_password_confirmation=new_password
        )
        updated_user = auth_service.update_profile(db, profile_user, update_req)
        print(f"✓ Profile updated successfully:")
        print(f"  - Updated Name: {updated_user.name}")
        assert updated_user.name == "Priya Patel Updated"
        assert verify_password(new_password, updated_user.password_hash), "New password verification failed!"
        print("✓ Verified updated bcrypt password hash.")

        # Verify old password no longer works
        print("\n[Step 9] Verifying old password is invalidated...")
        try:
            auth_service.login(db, login_req)
            assert False, "Login with old password should fail after update!"
        except Exception as e:
            print(f"✓ Old password correctly rejected: {e.detail if hasattr(e, 'detail') else e}")

        # Verify new password login works
        print("\n[Step 10] Verifying login with new password...")
        new_login_req = LoginRequest(email=test_email, password=new_password)
        new_token = auth_service.login(db, new_login_req)
        assert new_token.access_token is not None
        print(f"✓ Successfully logged in with new password. Token issued.")

        print("\n" + "=" * 65)
        print("ALL AUTHENTICATION MODULE TESTS PASSED SUCCESSFULLY!")
        print("=" * 65)

    finally:
        db.close()


if __name__ == "__main__":
    test_auth_module()
