# MAIN.PY

# Add these imports
from sematic import ask_argo  # <-- this is the file with your ask_argo function
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime
import json
import os

# Import your modules
from database import SessionLocal, engine, Base
from schemas import UserCreate, UserLogin, ChatQuery
from models import User, ChatHistory
from crud import get_user_by_email, create_user, verify_password, get_user_by_username, create_chat_history, get_user_by_id

# Force database recreation
print("🔧 Recreating database tables...")

Base.metadata.create_all(bind=engine)
print("✅ Database tables recreated successfully!")

app = FastAPI(title="FloatChat API", version="1.0.0")

# CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173",  
        "http://127.0.0.1:5173",],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Health check endpoint
@app.get("/")
def health_check():
    return {"status": "OK", "message": "FloatChat API is running", "timestamp": datetime.utcnow().isoformat()}

# Signup endpoint
# Signup endpoint
@app.post("/signup")
def signup(user: UserCreate, db: Session = Depends(get_db)):
    # 1. Check if email already exists
    db_user_email = get_user_by_email(db, user.email)
    if db_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="❌ Email already registered"
        )


    # 2. Check if username already exists
    db_user_username = get_user_by_username(db, user.username)
    if db_user_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="❌ Username already taken"
        )

    try:
        # 3. Create new user (make sure create_user hashes password!)
        new_user = create_user(db, user.username, user.email, user.password)

        return {
            "message": "✅ User created successfully",
            "user": {
                "id": new_user.id,
                "username": new_user.username,
                "email": new_user.email,
                "avatar": new_user.avatar,
                "name": new_user.name
            }
        }

    except Exception as e:
        # Print to console for debugging
        import traceback
        print("❌ Error creating user:")
        traceback.print_exc()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"⚠ Unexpected error during signup: {str(e)}"
        )

# Login endpoint
@app.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    try:
        db_user = get_user_by_email(db, user.email)
        if not db_user or not verify_password(user.password, db_user.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        return {
            "message": "Login successful",
            "user": {
                "id": db_user.id, 
                "username": db_user.username, 
                "email": db_user.email,
                "avatar": db_user.avatar,
                "name": db_user.name
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error during login: {str(e)}"
        )

# Chat endpoint
@app.post("/sematic")
def chat(query: ChatQuery, db: Session = Depends(get_db)):
    try:
        # Verify user exists (optional for guest queries)
        db_user = None
        if hasattr(query, "user_id") and query.user_id:
            db_user = get_user_by_id(db, query.user_id)
            if not db_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

        # Generate response
        response_content = generate_chat_response(query.query)

        # Ensure response_content has all expected keys
        response_data = {
            "role": "bot",
            "content": response_content.get("content", "No response available"),
            "data": response_content.get("data", []),
            "summary": response_content.get("summary", {}),
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }

        # Save to chat history only if user exists
        if db_user:
            try:
                create_chat_history(
                    db,
                    query.user_id,
                    query.query,
                    json.dumps(response_data)
                )
            except Exception as e:
                print("⚠ Failed to save chat history:", e)

        return response_data

    except Exception as e:
        import traceback
        traceback.print_exc()  # <-- logs full Python traceback
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing chat request: {str(e)}"
        )


def generate_chat_response(query: str):
    try:
        results = ask_argo(query)

        if not isinstance(results, list):
            print("⚠ ask_argo returned non-list:", results)
            results = []

        content_list = []
        data_list = []

        # Initialize summary counters
        total_floats = 0
        temp_sum = 0
        salinity_sum = 0
        depths = []

        for r in results:
            if not isinstance(r, dict):
                print("⚠ Skipping invalid result:", r)
                continue

            content_list.append(r.get("answer", "No answer found"))

            data_list.append({
                "metadata_id": r.get("metadata_id"),
                "column": r.get("column"),
                "answer": r.get("answer"),
                "temperature": r.get("temperature"),
                "salinity": r.get("salinity"),
                "depth": r.get("depth")
            })

            # Update summary
            if r.get("temperature") is not None:
                temp_sum += r["temperature"]
            if r.get("salinity") is not None:
                salinity_sum += r["salinity"]
            if r.get("depth") is not None:
                depths.append(r["depth"])
            total_floats += 1

        avg_temp = round(temp_sum / total_floats, 2) if total_floats else None
        avg_salinity = round(salinity_sum / total_floats, 2) if total_floats else None
        depth_range = f"{min(depths)}-{max(depths)}" if depths else None

        summary = {
            "totalFloats": total_floats,
            "avgTemperature": avg_temp,
            "avgSalinity": avg_salinity,
            "depthRange": depth_range
        }

        content_text = "\n\n".join(content_list) if content_list else "No data found."

        return {
            "content": content_text,
            "data": data_list,
            "summary": summary
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "content": f"⚠ Error generating response: {str(e)}",
            "data": [],
            "summary": {}
        }

# Get user chat history
@app.get("/sematic/history/{user_id}")
def get_chat_history(user_id: int, db: Session = Depends(get_db)):
    try:
        # Verify user exists
        db_user = get_user_by_id(db, user_id)
        if not db_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        chat_history = get_chat_history_by_user(db, user_id)
        
        formatted_history = []
        for chat in chat_history:
            try:
                response_data = json.loads(chat.response)
                formatted_history.append({
                    "id": chat.id,
                    "user_id": chat.user_id,
                    "query": chat.query,
                    "response": response_data,
                    "timestamp": chat.timestamp.isoformat()
                })
            except json.JSONDecodeError:
                # Handle old format responses
                formatted_history.append({
                    "id": chat.id,
                    "user_id": chat.user_id,
                    "query": chat.query,
                    "response": {"content": chat.response},
                    "timestamp": chat.timestamp.isoformat()
                })
        
        return {
            "user_id": user_id,
            "chat_history": formatted_history,
            "total_chats": len(chat_history)
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving chat history: {str(e)}"
        )

# Get user profile
@app.get("/user/{user_id}")
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    try:
        db_user = get_user_by_id(db, user_id)
        if not db_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        return {
            "user": {
                "id": db_user.id,
                "username": db_user.username,
                "email": db_user.email,
                "avatar": db_user.avatar,
                "name": db_user.name,
                "created_at": db_user.created_at.isoformat() if db_user.created_at else None
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving user profile: {str(e)}"
        )
    
    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
