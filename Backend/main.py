from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from database import SessionLocal, Question #schema

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

model = SentenceTransformer("all-MiniLM-L6-v2")

#connect db
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

#schema
class QuestionRequest(BaseModel):
    question: str

class AnswerRequest(BaseModel):
    question_id: int
    answer: str

@app.post("/check_question/")
def check_question(data: QuestionRequest, db: Session = Depends(get_db)):
    question_text = data.question  
    all_questions = db.query(Question).all()

    question_embedding = model.encode([question_text])#vectorization of i/p text

    for existing in all_questions:
        existing_embedding = model.encode([existing.text])  #vectorize all exisiting ques to comp
        similarity_score = cosine_similarity(question_embedding, existing_embedding)[0][0]

        if similarity_score > 0.7: #comparision
            return {"exists": True, "answer": existing.answer}

    # checking for exisiting answer
    existing_question = db.query(Question).filter(Question.text == question_text).first()
    if existing_question:
        return {"exists": True, "answer": existing_question.answer}

    # posting new ques
    new_entry = Question(text=question_text, answer=None)
    db.add(new_entry)
    db.commit()
    db.refresh(new_entry)

    return {"exists": False, "question": {"id": new_entry.id, "text": new_entry.text}}

@app.get("/get_unanswered_questions/")
def get_unanswered_questions(db: Session = Depends(get_db)):
    questions = db.query(Question).filter(Question.answer == None).all()
    return [{"id": q.id, "text": q.text} for q in questions]

@app.post("/submit_answer/")
def submit_answer(data: AnswerRequest, db: Session = Depends(get_db)):
    question = db.query(Question).filter(Question.id == data.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    question.answer = data.answer
    db.commit()
    return {"message": "Answer submitted successfully"}

@app.get("/get_archive/")
def get_archive(db: Session = Depends(get_db)):
    questions = db.query(Question).filter(Question.answer != None).all()
    return [{"id": q.id, "text": q.text, "answer": q.answer} for q in questions]

@app.put("/update_answer/{question_id}/")
def update_answer(question_id: int, data: AnswerRequest, db: Session = Depends(get_db)):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    question.answer = data.answer
    db.commit()
    return {"message": "Answer updated successfully"}

@app.delete("/delete_answer/{question_id}/")
def delete_answer(question_id: int, db: Session = Depends(get_db)):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    question.answer = None
    db.commit()
    return {"message": "Answer deleted successfully"}

