from config.setting import env
from elasticapm.contrib.starlette import make_apm_client

apm = make_apm_client({
    'SERVICE_NAME': env.APM_SERVICE_NAME,
    'SERVER_URL': env.APM_SERVER_URL,
    'TRANSACTIONS_IGNORE_PATTERNS': '/ws*',
    'ENVIRONMENT': env.APP_ENV,
    'CAPTURE_BODY': 'all'
})
