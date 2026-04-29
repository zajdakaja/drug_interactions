import logging
import openai
from typing import Dict, List, Optional, Tuple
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


def gpt_enrich(
    drugs: List[str],
    interaction_data: Dict,
    api_key: Optional[str] = None
) -> Tuple[str, str]:
    """
    Enrich a known drug interaction with GPT-generated recommendations.
    
    Args:
        drugs: List of two drug names
        interaction_data: Dictionary containing severity, description, recommendation
        api_key: OpenAI API key (uses settings if not provided)
    
    Returns:
        Tuple of (recommendation, confidence)
        confidence is "high" if GPT was used successfully, "low" if fallback was used
    """
    if len(drugs) != 2:
        logger.warning("gpt_enrich expects exactly 2 drugs")
        return "Nieprawidłowe dane wejściowe.", "low"
    
    drug1, drug2 = drugs
    
    prompt = f"""
    You are a medical assistant specializing in drug interactions.
    
    Drug pair: {drug1} + {drug2}
    
    Known information:
    - Severity: {interaction_data.get('severity', 'unknown')}
    - Description: {interaction_data.get('description', 'No description available')}
    - Basic recommendation: {interaction_data.get('recommendation', 'Consult your doctor')}
    
    Provide an enhanced recommendation for a patient taking these drugs together.
    Focus on practical advice they can follow. Keep it concise (2-3 sentences max).
    Include any additional warnings or timing considerations if relevant.
    
    IMPORTANT: This is for educational purposes only. Always advise patients to consult healthcare professionals.
    """
    
    try:
        if not api_key:
            api_key = get_openai_api_key()
        
        openai.api_key = api_key
        
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=200
        )
        
        recommendation = response.choices[0].message.content.strip()
        logger.info(f"GPT enrichment successful for {drug1}+{drug2}")
        return recommendation, "high"
    
    except ValueError as e:
        logger.warning(f"OpenAI configuration error during enrichment: {e}")
        fallback = interaction_data.get('recommendation', 'Konsultacja z lekarzem zalecana.')
        return f"{fallback} (Analiza AI niedostępna)", "low"
    except Exception as e:
        logger.warning(f"GPT enrichment failed for {drug1}+{drug2}: {e}")
        fallback = interaction_data.get('recommendation', 'Konsultacja z lekarzem zalecana.')
        return f"{fallback} (Analiza AI niedostępna)", "low"
