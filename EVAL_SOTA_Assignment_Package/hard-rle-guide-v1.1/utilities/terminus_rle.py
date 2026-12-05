"""terminus-rle: Harbor's terminus-2 with one short prompt, used for every model.

Same loop, terminal, keystroke protocol, timeouts and turn cap as terminus-2. Two changes only: one
short, neutral prompt that every model accepts (terminus_rle_prompt.txt), so all models run on the same
harness; and a parser that requires just "commands" (no forced analysis/plan text).
"""
from pathlib import Path

from harbor.agents.terminus_2.terminus_2 import Terminus2

PROMPT = Path(__file__).with_name("terminus_rle_prompt.txt")


class TerminusRLE(Terminus2):
    @staticmethod
    def name() -> str:
        return "terminus-rle"

    def _get_prompt_template_path(self) -> Path:
        return PROMPT

    def _get_parser(self):
        parser = super()._get_parser()
        parser.required_fields = ["commands"]
        return parser
