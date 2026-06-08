# api.py - VERSIÓN CORREGIDA
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import os

# CitySense imports - VERSIÓN CORREGIDA SIN get_settings
from citysense.pilot.fi import FI_CONFIG
from citysense.climate.resilience import compute_urcs, compute_physical_resilience
from citysense.rag.intent import parse_intent

# En lugar de get_settings, usamos variables de entorno directamente
QDRANT_URL = os.getenv("CITYSENSE_VECTOR_STORE_URL", "http://localhost:6333")
PILOT_COUNTRY = os.getenv("CITYSENSE_PILOT_COUNTRY", "fi")

app = FastAPI(
    title="CitySense Urban Resilience API",
    description="API para consultas geoespaciales y cálculo de resiliencia urbana",
    version="1.0.0"
)

# Modelos de respuesta
class QueryResponse(BaseModel):
    query: str
    parsed_intent: Dict[str, Any]
    results_count: int
    urcs_score: Optional[float]
    physical_resilience: Optional[float]
    timestamp: datetime

class ResilienceResponse(BaseModel):
    district: str
    physical: float
    climate: float
    social: float
    infrastructure: float
    urcs_total: float
    interpretation: str

# Endpoint 1: Health check (sin get_settings)
@app.get("/health")
async def health_check():
    """Verifica que la API esté funcionando."""
    return {
        "status": "healthy",
        "pilot_configured": PILOT_COUNTRY,
        "qdrant_url": QDRANT_URL,
        "timestamp": datetime.now()
    }

# Endpoint 2: Consulta en lenguaje natural
@app.get("/query", response_model=QueryResponse)
async def spatial_query(
    q: str = Query(..., description="Consulta en lenguaje natural", examples=["social housing zones within 1 km of metro stations in Helsinki"]),
    include_resilience: bool = Query(True, description="Incluir cálculo de URCS")
):
    """
    Ejecuta una consulta geoespacial en lenguaje natural.
    """
    try:
        # 1. Parsear la consulta
        intent = parse_intent(q)
        
        # 2. Simular resultados (en producción: conectar a Qdrant)
        results = await _search_qdrant(intent)
        
        # 3. Calcular URCS si se solicita
        urcs_score = None
        physical_score = None
        
        if include_resilience and results:
            urcs_score = compute_urcs(
                physical=0.75,
                climate=0.60,
                social=0.55,
                infrastructure=0.80
            )
            physical_score = compute_physical_resilience(
                street_condition=0.70,
                building_age_norm=0.30,
                informality_score=0.10
            )
        
        # Convertir intent a dict manejando correctamente los tipos
        intent_dict = {
            "entity_types": list(intent.entity_types) if intent.entity_types else [],
            "spatial_relations": list(intent.spatial_relations) if intent.spatial_relations else [],
            "city": intent.city_scope,
            "country": intent.country_scope
        }
        
        return QueryResponse(
            query=q,
            parsed_intent=intent_dict,
            results_count=len(results),
            urcs_score=urcs_score,
            physical_resilience=physical_score,
            timestamp=datetime.now()
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Endpoint 3: Resiliencia por distrito
@app.get("/resilience/{district}", response_model=ResilienceResponse)
async def district_resilience(
    district: str,
    pilot: str = Query("fi", description="País piloto (fi, az)")
):
    """
    Calcula el Urban Resilience Composite Score para un distrito específico.
    """
    # Datos de distritos (ejemplo)
    district_data = {
        "kamppi": {"physical": 0.85, "climate": 0.70, "social": 0.80, "infrastructure": 0.90},
        "kallio": {"physical": 0.60, "climate": 0.55, "social": 0.65, "infrastructure": 0.70},
        "pasila": {"physical": 0.75, "climate": 0.65, "social": 0.60, "infrastructure": 0.75},
        "baku_center": {"physical": 0.55, "climate": 0.50, "social": 0.45, "infrastructure": 0.60},
        "baku_old": {"physical": 0.40, "climate": 0.45, "social": 0.50, "infrastructure": 0.45}
    }
    
    # Seleccionar datos según piloto
    if pilot == "fi":
        if district not in district_data:
            district = "kamppi"
    elif pilot == "az":
        if district not in ["baku_center", "baku_old"]:
            district = "baku_center"
    else:
        district = "kamppi"
    
    data = district_data[district]
    
    # Calcular URCS
    urcs = compute_urcs(
        physical=data["physical"],
        climate=data["climate"],
        social=data["social"],
        infrastructure=data["infrastructure"]
    )
    
    # Interpretación
    if urcs >= 0.80:
        interpretation = "Resiliencia alta - El distrito está bien preparado"
    elif urcs >= 0.60:
        interpretation = "Resiliencia media - Se requieren mejoras moderadas"
    elif urcs >= 0.40:
        interpretation = "Resiliencia baja - Se necesitan intervenciones prioritarias"
    else:
        interpretation = "Resiliencia crítica - Acción inmediata requerida"
    
    return ResilienceResponse(
        district=district.capitalize(),
        physical=data["physical"],
        climate=data["climate"],
        social=data["social"],
        infrastructure=data["infrastructure"],
        urcs_total=round(urcs, 3),
        interpretation=interpretation
    )

# Endpoint 4: Info de país piloto
@app.get("/pilot/{country}")
async def pilot_info(country: str):
    """Obtiene información del país piloto."""
    try:
        if country == "fi":
            return {
                "country": FI_CONFIG.country,
                "language": FI_CONFIG.language,
                "national_crs": FI_CONFIG.national_crs,
                "default_cities": list(FI_CONFIG.default_cities.keys()),
                "wuf13_dimensions": FI_CONFIG.wuf13_primary_dimensions
            }
        elif country == "az":
            from citysense.pilot.az import AZ_CONFIG
            return {
                "country": AZ_CONFIG.country,
                "language": AZ_CONFIG.language,
                "national_crs": AZ_CONFIG.national_crs,
                "default_cities": list(AZ_CONFIG.default_cities.keys())
            }
        else:
            raise HTTPException(status_code=404, detail=f"Pilot '{country}' not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading pilot: {str(e)}")

# Endpoint 5: Listar distritos disponibles
@app.get("/districts")
async def list_districts(pilot: str = Query("fi", description="País piloto")):
    """Lista los distritos disponibles para un piloto."""
    if pilot == "fi":
        districts = ["kamppi", "kallio", "pasila"]
    elif pilot == "az":
        districts = ["baku_center", "baku_old"]
    else:
        districts = []
    
    return {
        "pilot": pilot,
        "districts": districts,
        "description": "Distritos preconfigurados con datos de ejemplo"
    }

# Función simulada de búsqueda
async def _search_qdrant(intent) -> List[Dict]:
    """Simula una búsqueda en Qdrant."""
    # Placeholder para cuando tengas Qdrant funcionando
    return [
        {"id": 1, "name": "Alppila Housing Zone", "distance": 450, "type": "social_housing"},
        {"id": 2, "name": "Vallila Residential Area", "distance": 320, "type": "social_housing"},
        {"id": 3, "name": "Herttoniemi Zone", "distance": 580, "type": "mixed_use"},
    ]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)