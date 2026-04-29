import requests
import logging
from typing import Optional, Dict, List, Any

logger = logging.getLogger(__name__)

FDA_ENDPOINT = "https://api.fda.gov/drug/label.json"
RXNORM_ENDPOINT = "https://rxnav.nlm.nih.gov/REST/interaction/list.json"

# Cache validity period for RxNorm data (30 days in seconds)
RXNORM_CACHE_TTL_SECONDS = 30 * 24 * 60 * 60


"""
example function that connects to the FDA API, 
searches for a drug with the given name (in the brand_name field) and retrieves information such as description, 
warnings, etc..
"""
def fetch_drug_data_fda(drug_name: str) -> dict:
    """
    Retrieves drug data from the FDA public API (simplified example).
    Returns a dict with information about the drug.
    """
    try:
        params = {
            "search": f"openfda.brand_name:{drug_name}",
            "limit": 1
        }
        response = requests.get(FDA_ENDPOINT, params=params)
        response.raise_for_status()
        data = response.json()
        return data
    except Exception as e:
        print(f"FDA download error: {e}")
        return {}
    

def fetch_rxnorm_interactions(drug1: str, drug2: str) -> Optional[Dict[str, Any]]:
    """
    Fetch interaction data from RxNorm API for a drug pair.
    
    Args:
        drug1: First drug name (normalized)
        drug2: Second drug name (normalized)
    
    Returns:
        Dict with keys: severity, description, source, rxcui1, rxcui2
        or None if no data found or API error.
    """
    try:
        # RxNorm API expects pipe-separated drug names
        params = {
            "names": f"{drug1}|{drug2}"
        }
        
        response = requests.get(RXNORM_ENDPOINT, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        # Parse the response structure
        # Full structure: fullInteractionTypeGroup -> fullInteractionType -> interactionPair
        full_interaction_groups = data.get("fullInteractionTypeGroup", [])
        
        if not full_interaction_groups:
            logger.info(f"No RxNorm interactions found for {drug1}+{drug2}")
            return None
        
        # Collect all interactions from all groups
        all_interactions = []
        
        for group in full_interaction_groups:
            full_interaction_types = group.get("fullInteractionType", [])
            for interaction_type in full_interaction_types:
                interaction_pairs = interaction_type.get("interactionPair", [])
                for pair in interaction_pairs:
                    severity = pair.get("severity", "").lower()
                    description = pair.get("description", "")
                    
                    all_interactions.append({
                        "severity": severity,
                        "description": description
                    })
        
        if not all_interactions:
            return None
        
        # Take the first (most significant) interaction
        # Map severity to standardized format
        first = all_interactions[0]
        
        # Normalize severity to enum values
        severity_map = {
            "high": "high",
            "moderate": "moderate",
            "low": "low",
            "n/a": None
        }
        
        normalized_severity = severity_map.get(first["severity"], first["severity"])
        
        return {
            "severity": normalized_severity,
            "description": first["description"],
            "source": "rxnorm",
            "rxcui1": None,  # Would need additional API call to get
            "rxcui2": None
        }
        
    except requests.exceptions.Timeout:
        logger.warning(f"RxNorm API timeout for {drug1}+{drug2}")
        return None
    except requests.exceptions.RequestException as e:
        logger.warning(f"RxNorm API error for {drug1}+{drug2}: {e}")
        return None
    except (KeyError, ValueError) as e:
        logger.warning(f"RxNorm parsing error for {drug1}+{drug2}: {e}")
        return None
    

