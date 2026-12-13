from pathlib import Path

def edit(filename, old, new):
    p = Path(filename)
    t = p.read_text()
    if old not in t:
        raise RuntimeError(f"Unexpected source version: {filename}")
    p.write_text(t.replace(old, new))

edit("oyama/media/charts.py",
     "import matplotlib\nmatplotlib.use('Agg')\nimport matplotlib.pyplot as plt\n",
     "")
edit("oyama/media/charts.py", "    def draw():\n", "    def draw():\n        import matplotlib.pyplot as plt\n")
edit("oyama/config/settings.py", "from pydantic import BaseModel, field_validator",
     "from pydantic import BaseModel, ConfigDict, field_validator")
edit("oyama/config/settings.py", "class Settings(BaseModel):\n",
     "class Settings(BaseModel):\n    model_config = ConfigDict(hide_input_in_errors=True)\n")

edit("jpn/locales.py", "{lang}", "{language_name}")
edit("jpn/handlers/settings.py", "lang=lang_name,", "language_name=lang_name,")

edit("oyama/main.py", "    mistral = MistralClient(settings.MISTRAL_API_KEY)\n",
     "    mistral = MistralClient(settings.MISTRAL_API_KEY)\n    ai_probe = asyncio.create_task(mistral.probe())\n")
