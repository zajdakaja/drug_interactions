import logging
import openai
from fastapi import HTTPException

from app.config import get_settings

logger = logging.getLogger(__name__)


def get_openai_api_key() -> str:
    """Get OpenAI API key lazily from settings."""
    settings = get_settings()
    api_key = settings.OPENAI_API_KEY
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not configured. Please set it in the .env file.")
    return api_key


def get_drug_recommendations(drug_list, interactions):
    """
    Build a prompt and send it to GPT for drug interaction recommendations.
    """
    prompt = f"""
    You are a medical assistant. You analyse drug interactions: {drug_list}.
    Description of interactions:
    {interactions}
    What are the potential risks and what would you recommend to the patient?
    """

    try:
        api_key = get_openai_api_key()
        openai.api_key = api_key
        
        # Note: openai version in requirements.txt is 0.28
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except ValueError as e:
        logger.error(f"OpenAI configuration error: {e}")
        # Return a fallback message instead of raising HTTPException to allow graceful degradation
        return "Analiza AI jest niedostępna (brak klucza API)."
    except Exception as e:
        logger.error(f"GPT-4 call error: {e}")
        raise HTTPException(
            status_code=503,
            detail="Analiza interakcji leków jest tymczasowo niedostępna. Spróbuj ponownie później."
        )
