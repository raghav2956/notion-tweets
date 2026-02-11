from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import numpy as np


def cluster_highlights(highlights, n_clusters=5):
    """Group highlights into thematic clusters using TF-IDF + KMeans.

    Args:
        highlights: list of dicts with 'text' key
        n_clusters: number of themes to extract

    Returns:
        list of dicts: {'theme': str, 'highlights': [dicts]}
    """
    texts = [h['text'] for h in highlights]
    if not texts:
        return []

    n_clusters = min(n_clusters, len(texts))
    if n_clusters <= 0:
        n_clusters = 1

    vectorizer = TfidfVectorizer(stop_words='english', max_df=0.85, min_df=1)
    X = vectorizer.fit_transform(texts)

    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    kmeans.fit(X)
    labels = kmeans.labels_

    clusters = {}
    for i, lab in enumerate(labels):
        clusters.setdefault(lab, []).append(highlights[i])

    terms = vectorizer.get_feature_names_out()
    centers = kmeans.cluster_centers_

    out = []
    for lab, items in sorted(clusters.items()):
        center = centers[lab]
        top_idx = np.argsort(center)[-6:][::-1]
        top_terms = [terms[i] for i in top_idx if i < len(terms)]
        theme = ", ".join(top_terms)
        out.append({'theme': theme, 'highlights': items})

    # Sort by size descending
    out.sort(key=lambda c: -len(c['highlights']))
    return out


def organize_and_summarize(highlights, n_clusters=5):
    """Organize highlights into thematic clusters."""
    return cluster_highlights(highlights, n_clusters=n_clusters)
