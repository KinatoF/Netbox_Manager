#######################################################################
#  This file serves as the test configuration for CI runs of the     #
#  netbox_branching + change_review plugins (see                     #
#  .github/workflows/change-review-ci.yml). It is not intended for   #
#  production use - see docs/change-review-and-branching.md for a    #
#  real deployment's configuration.                                  #
#                                                                      #
#  netbox_branching requires DATABASES (not DATABASE) to be wrapped   #
#  in DynamicSchemaDict, which can't be set both here and in          #
#  local_settings.py without settings.py rejecting the duplicate      #
#  definition - so this file defines only DATABASE, and the CI        #
#  workflow writes a local_settings.py alongside it to apply the      #
#  DynamicSchemaDict wrapping, exactly as documented for a real       #
#  deployment in docs/change-review-and-branching.md.                 #
#######################################################################

ALLOWED_HOSTS = ['*']

DATABASE = {
    'NAME': 'netbox',
    'USER': 'netbox',
    'PASSWORD': 'netbox',
    'HOST': 'localhost',
    'PORT': '',
    'CONN_MAX_AGE': 300,
}

PLUGINS = [
    'netbox_branching',
    'change_review',
]

RQ = {
    'COMMIT_MODE': 'auto',
}

REDIS = {
    'tasks': {
        'HOST': 'localhost',
        'PORT': 6379,
        'USERNAME': '',
        'PASSWORD': '',
        'DATABASE': 0,
        'SSL': False,
    },
    'caching': {
        'HOST': 'localhost',
        'PORT': 6379,
        'USERNAME': '',
        'PASSWORD': '',
        'DATABASE': 1,
        'SSL': False,
    }
}

SECRET_KEY = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'

DEFAULT_PERMISSIONS = {}

API_TOKEN_PEPPERS = {
    1: 'TEST-VALUE-DO-NOT-USE-TEST-VALUE-DO-NOT-USE-TEST-VALUE-DO-NOT-USE',
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': True
}
