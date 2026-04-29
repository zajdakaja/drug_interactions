"""
Seed data for drug interactions.
Contains 8 predefined drug pairs with known interactions.
"""

import logging
from typing import List

from sqlalchemy.orm import Session

from app.data_store import DrugInteraction

logger = logging.getLogger(__name__)

SEED_INTERACTIONS = [
    {
        "drug1_name": "aspirin",
        "drug2_name": "ibuprofen",
        "severity": "moderate",
        "description": "Ibuprofen may reduce the cardioprotective effects of low-dose aspirin. "
                      "This interaction is clinically significant for patients taking aspirin "
                      "for cardiovascular prevention.",
        "recommendation": "If both drugs are needed, take aspirin at least 30 minutes "
                         "before or 8 hours after ibuprofen. Consult your doctor for "
                         "personalized advice.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "warfarin",
        "drug2_name": "aspirin",
        "severity": "high",
        "description": "Concurrent use increases risk of bleeding significantly. "
                      "Aspirin inhibits platelet function while warfarin inhibits clotting factors, "
                      "leading to additive anticoagulant effects.",
        "recommendation": "Avoid this combination unless specifically prescribed by a doctor. "
                         "If used together, close monitoring of INR and signs of bleeding is essential.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "warfarin",
        "drug2_name": "ibuprofen",
        "severity": "high",
        "description": "NSAIDs like ibuprofen increase the risk of gastrointestinal bleeding "
                      "and may enhance the anticoagulant effect of warfarin.",
        "recommendation": "Avoid regular use of ibuprofen with warfarin. If pain relief is needed, "
                         "consult your doctor about alternatives like acetaminophen.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "metformin",
        "drug2_name": "alcohol",
        "severity": "moderate",
        "description": "Alcohol increases the risk of lactic acidosis with metformin and may "
                      "also cause hypoglycemia (low blood sugar) or hyperglycemia (high blood sugar) "
                      "depending on consumption patterns.",
        "recommendation": "Limit alcohol consumption while taking metformin. "
                         "Avoid drinking on an empty stomach and never exceed recommended limits.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "lisinopril",
        "drug2_name": "potassium",
        "severity": "moderate",
        "description": "ACE inhibitors like lisinopril can increase potassium levels. "
                      "Taking additional potassium supplements may lead to hyperkalemia, "
                      "a potentially dangerous condition.",
        "recommendation": "Do not take potassium supplements with lisinopril unless prescribed. "
                         "Avoid salt substitutes containing potassium. Have potassium levels monitored regularly.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "simvastatin",
        "drug2_name": "grapefruit",
        "severity": "moderate",
        "description": "Grapefruit contains compounds that inhibit the enzyme CYP3A4, "
                      "which metabolizes simvastatin. This can increase drug levels in the blood "
                      "and raise the risk of muscle problems.",
        "recommendation": "Avoid grapefruit and grapefruit juice while taking simvastatin. "
                         "If you accidentally consume grapefruit, watch for muscle pain or weakness.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "omeprazole",
        "drug2_name": "clopidogrel",
        "severity": "moderate",
        "description": "Omeprazole may reduce the effectiveness of clopidogrel by inhibiting "
                      "the CYP2C19 enzyme needed to convert clopidogrel to its active form.",
        "recommendation": "Consider alternative PPIs like pantoprazole if acid reflux treatment is needed. "
                         "Discuss with your cardiologist before making any changes.",
        "source": "manual_seed",
    },
    {
        "drug1_name": "sertraline",
        "drug2_name": "tramadol",
        "severity": "high",
        "description": "Both drugs increase serotonin levels. Combined use raises the risk of "
                      "serotonin syndrome, a potentially life-threatening condition. "
                      "Additionally, sertraline may increase the risk of seizures from tramadol.",
        "recommendation": "This combination should only be used under close medical supervision. "
                         "Seek immediate medical attention if you experience agitation, rapid heartbeat, "
                         "muscle rigidity, or confusion.",
        "source": "manual_seed",
    },
]


def seed_interactions(db: Session) -> int:
    """
    Seed the drug_interactions table with predefined pairs.
    Uses INSERT ... ON CONFLICT DO NOTHING for safe re-runs.
    Returns the number of successfully inserted rows.
    """
    inserted_count = 0
    
    for interaction_data in SEED_INTERACTIONS:
        try:
            existing = db.query(DrugInteraction).filter(
                (DrugInteraction.drug1_name == interaction_data["drug1_name"]) &
                (DrugInteraction.drug2_name == interaction_data["drug2_name"])
            ).first()
            
            if existing:
                logger.debug(f"Interaction already exists: {interaction_data['drug1_name']} + {interaction_data['drug2_name']}")
                continue
            
            interaction = DrugInteraction(**interaction_data)
            db.add(interaction)
            inserted_count += 1
            logger.info(f"Seeded interaction: {interaction_data['drug1_name']} + {interaction_data['drug2_name']}")
        except Exception as e:
            logger.warning(f"Error seeding interaction {interaction_data.get('drug1_name', '?')} + {interaction_data.get('drug2_name', '?')}: {e}")
    
    try:
        db.commit()
        logger.info(f"Successfully seeded {inserted_count} drug interactions")
    except Exception as e:
        logger.error(f"Error committing seed data: {e}")
        db.rollback()
    
    return inserted_count


def load_seed_if_empty(db: Session) -> bool:
    """
    Load seed data only if the drug_interactions table is empty.
    Returns True if seeding was performed, False otherwise.
    """
    try:
        count = db.query(DrugInteraction).count()
        if count == 0:
            logger.info("Drug interactions table is empty. Loading seed data...")
            seed_interactions(db)
            return True
        else:
            logger.info(f"Drug interactions table already has {count} entries. Skipping seed.")
            return False
    except Exception as e:
        logger.warning(f"Error checking/loading seed data: {e}")
        return False
