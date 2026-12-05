"""terminus-rle: Harbor's terminus-2 with one short prompt, used for every model.

Same loop, terminal, keystroke protocol, timeouts and turn cap as terminus-2. Three changes only: one
short, neutral prompt that every model accepts (terminus_rle_prompt.txt), so all models run on the same
harness; a parser that requires just "commands" (no forced analysis/plan text); and resume, so every
step of a multi-step task after the first continues the same conversation (`--resume-trajectory`).
"""
from pathlib import Path

from harbor.agents.terminus_2.terminus_2 import Terminus2

PROMPT = Path(__file__).with_name("terminus_rle_prompt.txt")
# A resumed step sends only the next message and the screen: the opening prompt is already in the chat.
CONTINUE = "{instruction}\n\nTerminal:\n{terminal_state}"


class TerminusRLE(Terminus2):
    capabilities = Terminus2.capabilities.model_copy(update={"resume": True})
    _resuming = False

    @staticmethod
    def name() -> str:
        return "terminus-rle"

    def _get_prompt_template_path(self) -> Path:
        return PROMPT

    def _get_parser(self):
        parser = super()._get_parser()
        parser.required_fields = ["commands"]
        return parser

    # ponytail: Terminus2.run() always assigns a fresh Chat. While resuming, that assignment keeps the
    # old one, so the model sees every earlier step; this hooks one line instead of copying run().
    @property
    def _chat(self):
        return self.__dict__.get("_chat_kept")

    @_chat.setter
    def _chat(self, chat):
        if not (self._resuming and self.__dict__.get("_chat_kept") is not None):
            self.__dict__["_chat_kept"] = chat

    async def resume(self, instruction, environment, context):
        """The next step's message, in the same conversation and under the same session id."""
        opening, self._prompt_template = self._prompt_template, CONTINUE
        self._user_provided_session_id = self._session_id
        self._resuming = True
        # ponytail: Harbor 0.25.0 downloads the container's agent dir over the host's after a resumed step, and
        # that copy still holds the previous step's trajectory. Drop it so it cannot overwrite this step's.
        # Remove once Harbor clears it itself; first-prompt fails a run whose later step shows an earlier step.
        await environment.exec(f"rm -f {self.environment_logs_dir}/trajectory.json", user="root")
        try:
            await self.run(instruction, environment, context)
        finally:
            self._resuming, self._prompt_template = False, opening
