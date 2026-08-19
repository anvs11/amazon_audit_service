from pydantic import BaseModel, Field
from typing import List, Optional, Dict

# Базовые классы
class TopFactor(BaseModel):
    feature: str
    value: str
    impact: str  # "positive", "negative", "neutral"

class AspectAnalysis(BaseModel):
    aspect: str
    mentions: int
    share: float
    avg_rating: float
    sentiment: str

class ReviewItem(BaseModel):
    text: str
    rating: float

# Запросы
class AuditDay0Request(BaseModel):
    title: str
    description: str
    price: float
    store: str
    num_images: Optional[int] = 0

class AuditWeek2Request(BaseModel):
    day0_data: AuditDay0Request
    product_embedding: List[float]
    reviews: List[ReviewItem]
    week2_review_count: Optional[int] = None
    week2_avg_rating: Optional[float] = None

# Ответы
class AuditDay0Response(BaseModel):
    verdict: str
    probabilities: Dict[str, float]
    top_factors: List[TopFactor]
    recommendations: List[str]
    product_embedding: List[float]

class AuditWeek2Response(BaseModel):
    verdict: str
    probabilities: Dict[str, float]
    delta_probabilities: Optional[Dict[str, float]] = None
    top_factors: List[TopFactor]
    cosine_similarity: float
    recommendations: List[str]
    aspect_analysis: Optional[List[AspectAnalysis]] = None

