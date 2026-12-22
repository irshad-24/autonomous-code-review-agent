import unittest
from pathlib import Path
from unittest.mock import patch
import team

class Stack(unittest.TestCase):
    @patch.dict("os.environ",{"OLLAMA_BASE_URL":"http://host.docker.internal:11434/"})
    @patch("team.httpx.Client")
    def test_docker_ollama(self,client):
        team.request("local","example")
        self.assertEqual(client.return_value.__enter__.return_value.post.call_args.args[0],
                         "http://host.docker.internal:11434/api/generate")

    def test_no_write_token(self):
        self.assertNotIn("REVIEW_WRITE_TOKEN",Path(__file__).resolve().parents[1].joinpath("compose.app.yml").read_text())

    def test_no_dotenv_in_image(self):
        text=Path(__file__).resolve().parents[1].joinpath(".dockerignore").read_text()
        self.assertTrue(text.startswith("**"))
        self.assertNotIn("!.env",text)
