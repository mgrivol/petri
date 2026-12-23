from petri.api.application import create_app
from petri.config import Settings

app = create_app(Settings.from_environment())
