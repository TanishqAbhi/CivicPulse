import math
import os
import re
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from apps.complaints.models import Complaint, ComplaintSequence

CITY_CODES = {
    "hyderabad": "HYD",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "mumbai": "BOM",
    "pune": "PUN",
    "chennai": "MAA",
    "new delhi": "DEL",
    "delhi": "DEL",
    "ahmedabad": "AMD",
    "jaipur": "JAI",
    "kolkata": "CCU",
    "kochi": "COK",
}

STOPWORDS = {
    "the", "and", "for", "with", "near", "from", "that", "this", "there",
    "have", "been", "very", "here", "issue", "problem", "broken", "damaged",
    "please", "road", "area", "ward", "street", "main", "opposite", "beside",
}

UNRESOLVED_STATUSES = [
    Complaint.Status.SUBMITTED,
    Complaint.Status.UNDER_REVIEW,
    Complaint.Status.ACCEPTED,
    Complaint.Status.ASSIGNED,
    Complaint.Status.IN_PROGRESS,
    Complaint.Status.RESOLUTION_SUBMITTED,
    Complaint.Status.REOPENED,
]


def get_city_code(city):
    normalized = (city or "").strip().lower()
    if normalized in CITY_CODES:
        return CITY_CODES[normalized]
    letters = "".join(ch for ch in normalized.upper() if ch.isalpha())
    return (letters[:3] or "IND").ljust(3, "X")


def generate_complaint_reference(city):
    """Generate a unique race-free reference like CPI-HYD-2026-000001."""
    city_code = get_city_code(city)
    year = timezone.localdate().year
    with transaction.atomic():
        seq_obj, _ = ComplaintSequence.objects.select_for_update().get_or_create(
            city_code=city_code,
            year=year,
            defaults={"last_sequence": 0},
        )
        seq_obj.last_sequence += 1
        seq_obj.save(update_fields=["last_sequence"])
        return f"CPI-{city_code}-{year}-{seq_obj.last_sequence:06d}"


def validate_image_file(uploaded_file):
    """Validate uploaded photo size, extension, content type, and image integrity."""
    if uploaded_file.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File '{uploaded_file.name}' exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    ext = os.path.splitext(uploaded_file.name)[1].lstrip(".").lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported image extension '.{ext}'. Allowed: {', '.join(sorted(settings.ALLOWED_IMAGE_EXTENSIONS))}."
        )

    content_type = getattr(uploaded_file, "content_type", "")
    if content_type and content_type.lower() not in settings.ALLOWED_IMAGE_CONTENT_TYPES:
        raise ValidationError("Invalid image content type. Upload JPG, PNG, or WEBP images.")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img.verify()
        uploaded_file.seek(0)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError(f"File '{uploaded_file.name}' is not a valid image.") from exc


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    p1 = math.radians(float(lat1))
    p2 = math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def tokenize_keywords(text):
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {t for t in tokens if len(t) > 2 and t not in STOPWORDS}


def find_potential_duplicates(
    *,
    category_id,
    city,
    locality,
    title,
    latitude=None,
    longitude=None,
    window_days=30,
    max_distance_km=1.5,
    threshold=0.45,
):
    """
    Deterministic rule-based duplicate scorer (no AI).
    Combines:
      - Category match (mandatory filter)
      - City match & locality token overlap (weight 0.35)
      - Geographic proximity via Haversine distance (weight 0.30)
      - Normalized title keyword Jaccard similarity (weight 0.35)
    """
    cutoff = timezone.now() - timedelta(days=window_days)
    candidates = (
        Complaint.objects.filter(
            category_id=category_id,
            city__iexact=city.strip(),
            status__in=UNRESOLVED_STATUSES,
            created_at__gte=cutoff,
        )
        .select_related("category", "department")
        .order_by("-support_count", "-created_at")[:60]
    )

    input_title_tokens = tokenize_keywords(title)
    input_loc_tokens = tokenize_keywords(locality)
    input_loc_lower = (locality or "").strip().lower()

    matches = []
    for cmp_obj in candidates:
        reasons = ["Same infrastructure category and city"]
        score = 0.0

        # 1. Locality match (up to 0.35)
        cmp_loc_lower = cmp_obj.locality.strip().lower()
        cmp_loc_tokens = tokenize_keywords(cmp_obj.locality)
        if input_loc_lower and cmp_loc_lower == input_loc_lower:
            score += 0.35
            reasons.append("Exact locality match")
        elif input_loc_tokens and cmp_loc_tokens:
            loc_union = input_loc_tokens | cmp_loc_tokens
            loc_jaccard = len(input_loc_tokens & cmp_loc_tokens) / len(loc_union)
            if loc_jaccard > 0:
                score += 0.35 * loc_jaccard
                reasons.append("Similar locality")

        # 2. Geo proximity (up to 0.30)
        distance_km = None
        if (
            latitude is not None
            and longitude is not None
            and cmp_obj.latitude is not None
            and cmp_obj.longitude is not None
        ):
            distance_km = round(
                haversine_km(latitude, longitude, cmp_obj.latitude, cmp_obj.longitude), 3
            )
            if distance_km <= max_distance_km:
                geo_factor = max(0.0, 1.0 - (distance_km / max_distance_km))
                score += 0.30 * max(0.35, geo_factor)
                reasons.append(f"Within {distance_km:.2f} km")

        # 3. Title keyword overlap (up to 0.35; scaled if no coords)
        cmp_title_tokens = tokenize_keywords(cmp_obj.title)
        if input_title_tokens and cmp_title_tokens:
            union = input_title_tokens | cmp_title_tokens
            jaccard = len(input_title_tokens & cmp_title_tokens) / len(union)
            weight = 0.55 if (latitude is None or cmp_obj.latitude is None) else 0.35
            if jaccard > 0:
                score += weight * jaccard
                reasons.append("Similar title keywords")

        if score >= threshold:
            matches.append(
                {
                    "id": cmp_obj.id,
                    "reference_number": cmp_obj.reference_number,
                    "title": cmp_obj.title,
                    "city": cmp_obj.city,
                    "locality": cmp_obj.locality,
                    "status": cmp_obj.status,
                    "priority": cmp_obj.priority,
                    "support_count": cmp_obj.support_count,
                    "created_at": cmp_obj.created_at,
                    "distance_km": distance_km,
                    "similarity_score": round(min(score, 1.0), 2),
                    "match_reasons": reasons,
                }
            )

    matches.sort(key=lambda item: (item["similarity_score"], item["support_count"]), reverse=True)
    return matches[:5]
