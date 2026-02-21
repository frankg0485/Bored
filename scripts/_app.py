"""Shared app bootstrap for all scripts."""
from dotenv import load_dotenv
load_dotenv()
from backend.app import create_app

def get_app():
    return create_app()
