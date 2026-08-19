import re
import numpy as np
import pandas as pd
import contractions

repeat_pattern = re.compile(r'([a-zA-Z\-])\1{2,}', re.IGNORECASE)
html_tag_pattern = re.compile(r'<[a-zA-Z/][^>]*>')


def clean_text(text: str) -> str:
    if not isinstance(text, str) or pd.isna(text):
        return ""
    text = text.lower()
    text = contractions.fix(text)
    text = repeat_pattern.sub(r'\1', text)
    text = re.sub(r'&[#\w]+;', ' ', text)
    text = html_tag_pattern.sub(' ', text)
    text = text.replace('±', '+/-')
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'[@#$^&*_=\[\]{}|\\<>`~]', ' ', text)
    text = text.strip('"').strip("'").strip()
    text = re.sub(r'\s+', ' ', text)
    if len(text) > 1500:
        text = text[:1500]
    return text


def compute_day0_features(title: str, description: str, price: float, store: str, num_images: int) -> tuple:
    clean_title = clean_text(title)
    clean_desc = clean_text(description)
    combined_text = f"{clean_title} {clean_desc}"

    features = {
        'log_price': np.log1p(price),
        'has_price': 1 if price > 0 else 0,
        'num_images': num_images,
        'title_length': len(clean_title),
        'desc_length': len(clean_desc),
        'has_exclamation': 1 if ('!' in title or '!' in description) else 0,
        'is_minimalist_desc': 1 if len(clean_desc) <= 50 else 0,
        'store': store,
        'store_freq': 0.0 # Заглушка, как и договаривались
    }
    return features, combined_text
