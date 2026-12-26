"""Three agents that confirm tomorrow's repair visits. Start with: seed, then run."""

import json
from datetime import date, datetime

import typer
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from rich.console import Console
from rich.table import Table

from . import settings
from .cases import CASES, check
from .faq import Faq
from .graph import CALL, build_day
from .language_model import LanguageModel
from .phone import KeyboardPhone, ScriptedPhone
from .state import Tools
from .store_mongo import CallLog
from .store_pg import Bookings, tomorrow

app = typer.Typer(add_completion=False, help=__doc__)
out = Console()


def scripts() -> dict[str, dict]:
    mock = json.loads((settings.ROOT / "data/mock.json").read_text())
    return {v["id"]: v["script"] for v in mock["visits"]}


def make_tools(phones=None) -> Tools:
    """One phone per visit for the whole run, so a script continues where it stopped."""
    model, open_phones = LanguageModel(), {}

    def phone_for(visit):
        if visit["id"] not in open_phones:
            open_phones[visit["id"]] = phones(visit)
        return open_phones[visit["id"]]

    return Tools(db=Bookings(), log=CallLog(), language=model, faq=Faq(model), phone_for=phone_for)


def new_run_id(prefix: str) -> str:
    return f"{prefix}-{datetime.now():%m%d-%H%M%S}"


def print_schedule(rows: list[dict]) -> None:
    table = Table(title="Tomorrow's schedule by technician", show_lines=False)
    for column in ("technician", "slot", "customer", "appliance", "status", "reason"):
        table.add_column(column, overflow="fold")
    for row in rows:
        table.add_row(*(str(row[c.header] or "") for c in table.columns))
    out.print(table)


def print_cases(cases: list[dict]) -> None:
    table = Table(title="Cases for a human")
    for column in ("visit", "kind", "urgent", "reason"):
        table.add_column(column, overflow="fold")
    for case in cases:
        table.add_row(case["visit_id"], case["kind"], "YES" if case["urgent"] else "",
                      case["reason"])
    out.print(table)


@app.command()
def seed():
    """Fill both databases with the mock data for tomorrow."""
    Bookings().seed()
    CallLog().clear()
    out.print(f"10 visits, 3 technicians, 4 waiting customers for {tomorrow():%d %b %Y}.")


@app.command()
def run(show: bool = typer.Option(True, help="print the calls"),
        speak: bool = typer.Option(False, help="read the agent's lines aloud (macOS)"),
        parallel: int = typer.Option(1, help="how many calls at the same time")):
    """Call all ten customers and build the schedule. Stops where a human has to decide."""
    run_id, by_visit = new_run_id("evening"), scripts()

    def phones(visit):
        if show:
            out.print(f"\n[bold]{visit['id']} {visit['customer']}[/], {visit['appliance']},"
                      f" {visit['slot']}")
        return ScriptedPhone(by_visit[visit["id"]], show=show, speak=speak)

    config = {"configurable": {"thread_id": run_id}, "max_concurrency": parallel,
              "run_name": run_id}
    with PostgresSaver.from_conn_string(settings.POSTGRES_URL) as saver:
        saver.setup()
        result = build_day(saver).invoke(
            {"run_id": run_id, "day": tomorrow().isoformat(), "calls": []},
            config, context=make_tools(phones))
    print_cases(CallLog().cases_for_humans(run_id))
    if "__interrupt__" in result:
        out.print(f"\nWaiting for a person. Continue with: [bold]repair-line review {run_id}[/]")
    else:
        print_schedule(result["schedule"])


@app.command()
def review(run_id: str,
           keep: str = typer.Option("", help="visit ids to keep, for example V05,V08"),
           ask: bool = typer.Option(True, help="ask for each case")):
    """The human part: decide which open visits stay. Works after a restart too."""
    config = {"configurable": {"thread_id": run_id}, "run_name": f"{run_id}-review"}
    with PostgresSaver.from_conn_string(settings.POSTGRES_URL) as saver:
        graph = build_day(saver)
        waiting = [i for t in graph.get_state(config).tasks for i in t.interrupts]
        if not waiting:
            raise typer.Exit(out.print("Nothing to decide for this run.") or 0)
        kept = {v.strip() for v in keep.split(",") if v.strip()}
        decisions = {}
        for case in waiting[0].value:
            visit_id = case["visit_id"]
            if ask and not kept:
                answer = out.input(f"{visit_id} {case['customer']}: {case['reason']}\n"
                                   "  keep the visit tomorrow? \\[y/n] ")
                decisions[visit_id] = "keep" if answer.strip().lower() == "y" else "release"
            else:
                decisions[visit_id] = "keep" if visit_id in kept else "release"
        result = graph.invoke(Command(resume=decisions), config, context=make_tools())
    print_schedule(result["schedule"])


@app.command()
def call(visit_id: str, speak: bool = False):
    """Play the customer yourself: type the key and the replies, in Hindi or English."""
    tools = make_tools(lambda visit: KeyboardPhone(speak=speak))
    day = tomorrow()
    visit = next(v for v in tools.db.visits(day) if v["id"] == visit_id.upper())
    result = CALL.invoke({"run_id": new_run_id("live"), "visit": visit | {"day": day.isoformat()},
                          "transcript": [], "cases": []}, context=tools)
    out.print(f"\nResult: [bold]{result['status']}[/]", result.get("reply") or "")
    if result["cases"]:
        print_cases(result["cases"])


@app.command()
def cases(only: int = typer.Option(0, help="run just one case"), show: bool = True,
          save: bool = typer.Option(False, help="write docs/TEST_RESULTS.md")):
    """Run the eight test cases from the task and compare them with what should happen."""
    table = Table(title="The eight test cases")
    for column in ("case", "customer behaviour", "status", "to a human", "slot", "result"):
        table.add_column(column, overflow="fold")
    failed, page = 0, [
        "# Results for the eight test cases", "",
        f"Written by `repair-line cases --save` with the model `{settings.CHAT_MODEL}`.", ""]
    for case in [c for c in CASES if only in (0, c.number)]:
        tools = make_tools(lambda visit, s=case.script: ScriptedPhone(s, show=show))
        tools.db.seed()
        day, run_id = tomorrow(), new_run_id(f"case{case.number}")
        visit = next(v for v in tools.db.visits(day) if v["id"] == case.visit_id)
        out.print(f"\n[bold]Case {case.number}: {case.title}[/]")
        result = CALL.invoke(
            {"run_id": run_id, "visit": visit | {"day": day.isoformat()},
             "transcript": [], "cases": []},
            {"run_name": f"case {case.number}: {case.title}"}, context=tools)
        wrong = check(case, result, tools, run_id)
        failed += bool(wrong)
        table.add_row(str(case.number), case.title, result["status"],
                      "; ".join(c["reason"] for c in result["cases"]), case.slot,
                      "[green]passed[/]" if not wrong else "[red]" + "; ".join(wrong) + "[/]")
        page += case_page(case, result, wrong)
    out.print(table)
    if save:
        (settings.ROOT / "docs/TEST_RESULTS.md").write_text("\n".join(page))
    raise typer.Exit(1 if failed else 0)


def case_page(case, result, wrong) -> list[str]:
    lines = [f"## Case {case.number}: {case.title}", "",
             f"**{'Failed: ' + '; '.join(wrong) if wrong else 'Passed.'}**"
             f" Status `{result['status']}`, slot after the call: {case.slot}.", ""]
    lines += [f"- To a human ({c['kind']}{', urgent' if c['urgent'] else ''}): {c['reason']}"
              for c in result["cases"]]
    lines += ["", "```text"]
    lines += [f"{t['speaker']:8}  {t['text']}" for t in result["transcript"]]
    return lines + ["```", ""]


@app.command()
def schedule(day: str = typer.Argument(None)):
    """The SQL query from the task: tomorrow's schedule by technician."""
    print_schedule(Bookings().schedule(date.fromisoformat(day) if day else tomorrow()))


@app.command()
def humans(run_id: str = typer.Argument(None)):
    """The MongoDB query from the task: cases that were sent to a human."""
    print_cases(CallLog().cases_for_humans(run_id))


@app.command()
def evaluate():
    """Measure the model: 30 replies to read, 15 questions to answer or to refuse."""
    from .evaluate import questions, replies

    for title, part in (("Replies read correctly", replies), ("Questions handled", questions)):
        results = part()
        for said, wrong in results:
            if wrong:
                out.print("[red]wrong[/]", said, "|", "; ".join(wrong))
        out.print(f"{title}: {sum(not w for _, w in results)} of {len(results)}")


@app.command()
def diagram():
    """Write docs/FLOW.md. The pictures come straight from the code."""
    text = "# The graphs\n\nWritten by `repair-line diagram`, so they always match the code.\n"
    for title, graph in (("One phone call", CALL), ("The whole evening", build_day())):
        text += f"\n## {title}\n\n```mermaid\n{graph.get_graph(xray=1).draw_mermaid()}```\n"
    (settings.ROOT / "docs/FLOW.md").write_text(text)
    out.print("docs/FLOW.md written")


if __name__ == "__main__":
    app()
