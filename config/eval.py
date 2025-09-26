from config.typesenseDb import db

class EvalEmbedConfig:
    """
    Configuration class for the embedding evaluator experiment.
    Holds all static settings and parameters.
    """
    
    # --- Core Paths & Names ---
    TYPESENSE_CLIENT = db
    MODEL_CACHE_DIR = "./embeddings_cache"
    TEMP_COLLECTION_NAME = "evaluator_modular_test"
    CSV_OUTPUT_PATH = "evaluation_results.csv"

    # --- Data & Embedding Setup ---
    PAGE_CONTENT_TEMPLATE = "Product: {product_name}. Details: {short_description}"
    TARGET_EMBED_COLUMN = 'vector_embed'

    # --- Iteration Lists ---
    MODELS_TO_TEST = [
        {'name' : 'all-MiniLM-L6-v2', 'dimension' : 384},
        {'name' : 'paraphrase-mpnet-base-v2', 'dimension' : 768}
    ]

    SEARCH_CONFIGS_TO_TEST = [
        {
            "q": "{category}",
            "query_by": "page_content",
            "vector_query": "vector:({vector}, alpha: {alpha}, k: {k}, distance_threshold: {threshold})",
            "sort_by": "_vector_distance:asc"
        },
        {
            "q": "*",
            "vector_query": "vector:({vector}, k: {k}, distance_threshold: {threshold})"
        }
    ]

    ITERATION_PARAMS = {
        "k": [1, 2, 3],
        "threshold": [0.15, 0.2, 0,3],
        "alpha": [0.3, 0.2],
    }

