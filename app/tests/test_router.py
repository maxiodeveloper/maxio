"""One input for everything: commands, unmistakable sentences, and the AI sorting the rest."""

from maxio.pet import page, router


def test_commands_and_their_short_forms():
    assert router.command("/image a red fox") == ("/image", "a red fox")
    assert router.command("/IMG a cat") == ("/image", "a cat") and router.command("/") == ("/help", "")
    assert router.command("/chart") == ("/chart", "") and router.command("/news") == ("/brief", "")
    assert router.command("/nonsense now") == ("?", "/nonsense")
    assert router.command("what is /image for?") is None


def test_unmistakable_sentences_need_no_ai():
    assert router.route("Read this chart.") == ("chart", "")
    assert router.route("can you analyze the chart please") == ("chart", "")
    assert router.route("draw me a fox in the snow") == ("image", "a fox in the snow")
    assert router.route("Make me a picture of a red fox") == ("image", "a red fox")
    # the same verbs in ordinary requests stay with the chat
    assert router.route("make a plan for my week") == ("chat", "make a plan for my week")
    assert router.route("draw up") == ("chat", "draw up")


def test_plain_questions_never_wait_for_the_sorting_step():
    asked = []
    kind, _ = router.route("Why is the sky blue?", lambda prompt: asked.append(prompt) or "image")
    assert kind == "chat" and asked == []
    long_text = "chart " * 80
    assert router.route(long_text, lambda prompt: "chart")[0] == "chat"  # long texts are for the chat


def test_the_ai_sorts_sentences_that_mention_a_feature():
    seen = []

    def model(prompt):
        seen.append(prompt)
        return " Brief.\n"

    assert router.route("any news on my coins this morning?", model) == ("brief", "any news on my coins this morning?")
    assert "any news on my coins this morning?" in seen[0]
    assert router.route("what is a double top chart pattern?", lambda p: "chat")[0] == "chat"
    assert router.route("is my wallet safe?", lambda p: "something odd")[0] == "chat"  # unknown word: chat
    assert router.route("is my wallet safe?", lambda p: None)[0] == "chat"  # the AI is asleep: chat
    assert router.route("look at the price chart for me", lambda p: "chart") == ("chart", "")


def test_dispatch_turns_kinds_into_what_the_page_does(tmp_path, monkeypatch):
    monkeypatch.setattr(page, "pet_chat", lambda: 1)
    monkeypatch.setattr(page.AI.store, "chunks", lambda chat: [], raising=False)
    assert page.dispatch("/help") == {"ok": True, "panel": "help"}
    assert page.dispatch("/brief") == {"ok": True, "panel": "desk"}
    assert page.dispatch("/score") == {"ok": True, "panel": "score"}
    assert page.dispatch("/pdf") == {"ok": True, "pick": "pdf", "do": "ai.pdf"}
    assert page.dispatch("/transcribe") == {"ok": True, "pick": "audio", "do": "studio.transcribe"}
    assert page.dispatch("/image")["ok"] is False and "for example" in page.dispatch("/image")["error"]
    assert "do not know /frobnicate" in page.dispatch("/frobnicate")["error"]
    monkeypatch.setattr(page.router, "route", lambda text, ask=None: ("pdf", text))
    assert page.dispatch("open a pdf for me")["pick"] == "pdf"
    monkeypatch.setattr(page.AI.store, "chunks", lambda chat: [object()], raising=False)
    monkeypatch.setattr(page, "installed", lambda vram: False)
    assert "AI model first" in page.dispatch("summarize the pdf")["error"]  # a PDF is attached: that is chat


def test_help_lists_every_command_and_the_page_knows_them():
    text = router.help_text()
    assert all(name in text for name, _, _ in router.COMMANDS)
    html = page.page_html()
    assert "__COMMANDS__" not in html and '"/image"' in html and "#ring .app { display: none; }" in html


def test_the_ai_cannot_turn_a_general_question_into_an_action():
    eager = lambda kind: (lambda prompt: kind)  # noqa: E731  an AI that always wants to act
    assert router.route("what is a double top chart pattern?", eager("chart"))[0] == "chat"
    assert router.route("what makes a good profile picture?", eager("image"))[0] == "chat"
    assert router.route("write a poem about my computer", eager("image"))[0] == "chat"  # no picture is named
    assert router.route("should I revoke old approvals in general?", eager("guard"))[0] == "chat"
    # the same topics, asked about the thing in front of them, are actions
    assert router.route("what is this chart telling me", eager("chart"))[0] == "chart"
    assert router.route("how fast is my computer?", eager("score"))[0] == "score"
    assert router.route("a logo for my coffee shop, please", eager("image"))[0] == "image"
