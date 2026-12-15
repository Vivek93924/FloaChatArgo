# create_users_table.py

from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import urllib.parse

# -----------------------------
# PostgreSQL connection setup
# -----------------------------
DB_HOST = "localhost"
DB_NAME = "argo_data3"    # change to your database name
DB_USER = "postgres"
DB_PASSWORD = "Vivek@07"
DB_PORT = "5432"

encoded_password = urllib.parse.quote(DB_PASSWORD)
connection_string = f"postgresql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(connection_string, echo=True)  # echo=True shows SQL statements

# -----------------------------
# Base class
# -----------------------------
Base = declarative_base()

# -----------------------------
# User model
# -----------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password = Column(String(200), nullable=False)  # hashed password
    avatar = Column(String(200), nullable=True)
    name = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# -----------------------------
# Create table
# -----------------------------
if __name__ == "__main__":
    print("🔧 Creating users table...")
    Base.metadata.create_all(engine)
    print("✅ Users table created successfully!")
