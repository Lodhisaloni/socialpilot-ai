import json
from openai import OpenAI
from .config import settings

FORBIDDEN_CLAIMS = ["#1", "number one", "guaranteed", "100% cure", "clinically proven"]

def validate_claims(text: str, business_details: str) -> list[str]:
    flags = []
    lower = text.lower()
    for phrase in FORBIDDEN_CLAIMS:
        if phrase in lower and phrase not in business_details.lower():
            flags.append(f"Potentially unsupported claim: '{phrase}'")
    return flags

def generate_content(data: dict) -> dict:
    prompt = f'''Create one social media post as strict JSON with keys caption, hashtags (array), cta.
Business: {data['business_name']}
Verified business details supplied by user: {data.get('business_details') or 'None supplied'}
Topic: {data['topic']}
Audience: {data['audience']}
Tone: {data['tone']}
Platform: {data['platform']}
Rules: Do not invent awards, certifications, prices, statistics, guarantees, product capabilities, locations, testimonials, or performance claims. If details are missing, use neutral language. Do not claim facts not supplied. Keep caption engaging and platform-appropriate.'''
    if settings.openai_api_key:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.ai_model,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": "You are a careful social media copywriter. Never fabricate business facts."}, {"role": "user", "content": prompt}],
            temperature=0.7,
        )
        result = json.loads(response.choices[0].message.content)
    else:
        result = {
            "caption": f"Discover {data['topic']} with {data['business_name']}. We are sharing this update for {data['audience'].lower()}. Learn more and follow us for future updates.",
            "hashtags": ["#SocialMedia", "#Community", "#Updates"],
            "cta": "Follow us to learn more."
        }
    result.setdefault("hashtags", [])
    result.setdefault("cta", "")
    result["claim_warnings"] = validate_claims(result.get("caption", "") + " " + result.get("cta", ""), data.get("business_details", ""))
    result["ai_provider"] = "OpenAI" if settings.openai_api_key else "Local demo generator (no API key configured)"
    return result
