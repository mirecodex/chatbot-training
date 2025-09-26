from elasticapm.contrib.starlette import ElasticAPM
from starlette.middleware.cors import CORSMiddleware
from .logger import apm
from .setting import env
#client = Client()
origins = env.ALLOWED_ORIGINS.split(",")

def setup_middleware(app):
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware, 
        allow_origins=origins, 
        allow_credentials=True, 
        allow_headers=["*"],
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        max_age=600,
    )
    
    # Add APM middleware
    app.add_middleware(ElasticAPM, client=apm)
