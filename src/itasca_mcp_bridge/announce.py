# -*- coding: utf-8 -*-
"""Per-version release highlights, shown to users right after a self-upgrade.

The announcements ship inside the package itself: after `start()`
self-upgrades and reloads, the freshly installed code knows exactly what
changed, so no network call or changelog fetch is needed. The startup
banner hook prints every entry in the `(old version, new version]` jump.

Maintaining `ANNOUNCEMENTS`:
- Add a key only for releases with user-visible improvements; silent
  fixes don't need one.
- Keep notes to one or two short lines each -- this prints in the ITASCA
  console on someone else's screen.
- Entries for old versions may be pruned; they only ever display for
  users jumping from a version older than them.

Must stay compatible with Python 3.6 (the 6.0/7.0 products' embedded interpreter).
"""

from .upgrade import _parse_version

ANNOUNCEMENTS = {
    # The (since, until] display window means a key can only ever show for
    # users upgrading from an older release through the self-upgrade path,
    # which first shipped in 0.2.0 -- so 0.2.1 is the earliest key that can
    # display, and it carries the 0.2.0 highlights too.
    "0.2.1": (
        "start() now keeps the bridge up to date: it checks PyPI for a newer "
        "release (Tsinghua mirror fallback) and self-upgrades before starting. "
        "Pin with start(auto_upgrade=False) or ITASCA_MCP_BRIDGE_AUTO_UPGRADE=0.",
        "After a self-upgrade, this whats-new list shows what the new release "
        "brings; reprint it anytime with itasca_mcp_bridge.whats_new().",
    ),
    "0.4.0": (
        "Transport switched from WebSocket to stdlib HTTP + SSE: the bridge is "
        "now HTTP-only and stays dependency-free (any embedded Python 3.6+).",
        "Your MCP client must speak HTTP+SSE -- use itasca-mcp >= 0.6.0. "
        "pfc-mcp / flac-mcp users: migrate to itasca-mcp (WebSocket clients can't connect).",
    ),
    "0.4.3": (
        "Self-upgrade fixed for consoles whose stdout lacks isatty: pip's "
        "progress bar crashed the download, so upgrades silently never landed "
        "(the stock pip of the 6.0/7.0 products was affected).",
        "The upgrade-failed hint now prints the product Python's full path -- "
        "a plain 'python' would install into the system interpreter instead.",
    ),
    "0.4.4": (
        "Multi-line itasca.command() batches are now safe end-to-end: FISH "
        "define blocks survive splitting, and a mid-batch 'model new' no "
        "longer leaves the bridge unreachable or tasks uninterruptible.",
        "6.0 products: interrupting a task now reports 'interrupted' (was 'failed'), "
        "and a live execute_code during cycling no longer silently stops the run.",
    ),
    "0.4.5": (
        "Fixed the bridge going silent when the agent cycles after a 'model new' "
        "or 'model restore' issued in the GUI console, File menu, or a called "
        ".dat: the bridge now repairs its cycle callbacks before every execution.",
        "Cycling inside a called .dat that itself contains 'model new' still "
        "blocks until the file returns -- run such files as inline commands.",
    ),
    "0.5.0": (
        "program call '<file>' now runs the data file inline, one command per "
        "engine call: a called .dat with 'model new' keeps the bridge reachable, "
        "stays interruptible, and its console output lands in the task log as "
        "it happens (nested calls, program return, label/line honored).",
    ),
    "0.5.1": (
        "6.0 products: called .dat header/comment lines no longer show twice in the "
        "task log, and interrupt_task now stops a task even when the engine "
        "swallows the interrupt inside a FISH command block (any engine: an "
        "interrupt takes effect at the next engine command).",
    ),
    "0.5.2": (
        "6.0 products: a mistyped execute_code command while a task cycles no longer "
        "silently cuts the task's model cycle/solve short -- the bridge resumes "
        "the remainder and notes it in the task log.",
        "6.0 products: model new/restore sent through execute_code during cycling no "
        "longer crashes the engine; interrupting a task keeps its captured "
        "output and leaves the next task's log clean.",
    ),
    "0.5.3": (
        "Fixed the bridge going silent for the whole length of a cycling "
        "command when the model was reset earlier in the same run: spellings "
        "the engine accepts ('mod new', 'model  new', 'model re ...') slipped "
        "past the callback repair, and every tool then timed out with the task "
        "uninterruptible until the command finished on its own.",
        "Callbacks are now repaired before every engine command instead of by "
        "matching command text. Verified on 6.0, 7.0 and 9.x products.",
    ),
    "0.5.4": (
        "Starting the bridge from a product console build now works. It used "
        "to report a successful start and then leave every request to time "
        "out.",
        "You no longer need the GUI open to use the bridge.",
    ),
    "0.5.5": (
        "6.0 products: a mistyped command no longer freezes the bridge. The engine's "
        "error dialog held every request until someone clicked OK; the bridge "
        "now closes it, and the error comes back the way it always did.",
        "Dialogs that ask you to decide something are still left for you.",
    ),
    "0.6.0": (
        "Your agent can now see what you type into the product GUI. Cells you "
        "run in the IPython pane and lines you enter at the command prompt, "
        "with what they printed, are handed to the agent on its next tool "
        "call, so it keeps up with what you do at the keyboard.",
        "Needs the matching itasca-mcp release on the agent side; older ones "
        "simply do not ask.",
    ),
    "0.6.1": (
        "A command you type at the prompt while the agent's task is cycling "
        "reaches the agent right away, marked as queued; its output follows "
        "once the engine runs it, which is when the current command ends "
        "(a stop or an error discards it instead).",
        "6.0/7.0 products: the prompt label is read correctly again after the "
        "first line you enter.",
    ),
    "0.6.2": (
        "6.0/7.0 products: starting the bridge a second time in the same session "
        "(start(port=...) after a port-in-use error, say) no longer closes the "
        "product; 0.6.1 could.",
    ),
    "0.6.3": (
        "Your agent now also sees what you do in the GUI without typing: the "
        "plots and data files you open, close or switch to, the items you add "
        "to a plot, and a data file you run with the editor's Execute button "
        "or Ctrl+E.",
        "Needs the matching itasca-mcp release on the agent side; older ones "
        "simply do not show it.",
    ),
    "0.6.4": (
        "An engine error that pops up a message box from a Python call (PFC "
        "7.0: a conveyor velocity not parallel to the facets) now comes back "
        "to your agent right away with the engine's message; before, the call "
        "hung until it timed out, and afterwards every cycle you started in "
        "the GUI stopped at once as 'interrupted by user'.",
        "A client disconnecting no longer prints a ConnectionAbortedError "
        "traceback in your console.",
    ),
    "0.6.5": (
        "Save files no longer carry the bridge's cycle callbacks: a .sav written "
        "while the bridge runs now restores cleanly in a session without it "
        "(6.0 products used to crash on the first cycle).",
        "Saves from earlier bridge versions still name them -- restore and re-save "
        "with the bridge running, or define _mcp_bridge_interrupt_check and "
        "_mcp_bridge_executor_callback as no-op functions before restoring without it.",
        "itasca_mcp_bridge.stop() takes the bridge down and leaves the product as "
        "before start(); itasca_mcp_bridge.status() shows version, port and "
        "whether the engine is busy.",
    ),
    "0.6.6": (
        "Fixes a PFC 6.0 crash on `model save` issued from inside a Python cycle "
        "callback (introduced in 0.6.5). Saving from a callback is safe again and "
        "the file still leaves out the bridge's callbacks.",
    ),
    "0.6.7": (
        "The scripts and data files your agent runs now appear in the Project "
        "pane's Data Files, and a file it changes while you have it open in the "
        "editor is reloaded right away (files with unsaved edits still ask you).",
        "Your agent now sees your edits too: when you save a data file in the "
        "editor it gets the diff, and it holds off writing a file you are editing.",
    ),
    "0.6.9": (
        "Your agent now sees which data files you are still editing, each time "
        "it looks, and tells you before writing one of them.",
        "Saving a file several times between two of its looks reaches it as one "
        "change with one diff.",
    ),
    "0.6.10": (
        "What you select in the data file editor is no longer handed to your "
        "agent (0.6.9 did, as text): point it at lines by number instead.",
    ),
    "0.6.11": (
        "Fixed a FLAC3D 9.8 GUI crash that could lose the project file after "
        "a session that created and deleted many plots.",
    ),
    "0.6.12": (
        "Commands your agent runs while a simulation is cycling no longer fill "
        "its replies, the task log or your console with 'Logging started' banners.",
        "If a command waits at a console prompt (e.g. model title with no title), "
        "the timeout now says to answer it in the engine console instead of restarting.",
    ),
    "0.6.13": (
        "Fixed plots going blank (an empty lavender pane) after your agent ran a "
        "script while a plot was open. If a plot is still blank, restart the program once.",
    ),
    "0.6.14": (
        "Your agent now sees when a dialog is open in the program (an error box, "
        "Options, a save prompt) and can tell you it is waiting for your answer.",
    ),
    "0.6.15": (
        "Fixed the 9.x window going blank after your agent ran a script in a "
        "freshly started program: the plot vanished and plots and data files "
        "would not open from the Project pane. Your view now stays where it is.",
        "If the middle pane is ever stuck on '[select content]', click once inside it.",
    ),
    "0.6.16": (
        "New: itasca_mcp_bridge.start(view_tracking=False) starts without "
        "following your plots, data files and dialogs. Try it if the program "
        "window crashes while the bridge is running.",
    ),
    "0.6.17": (
        "A task cut off when the program closed or crashed now shows as failed "
        "after a restart; it used to show as pending for good.",
    ),
    "0.6.18": (
        "A FISH function sent without its closing 'end' is now refused with an "
        "error; it used to freeze the program until you finished the function "
        "at the console.",
    ),
    "0.6.19": (
        "A running task whose script uses a variable named 'result' no longer "
        "fails when your agent queries the model during the run.",
    ),
    "0.6.20": (
        "A task that waited behind another one now reports only its own run "
        "time; the wait used to be counted in, so finish estimates ran long.",
        "Calling the bridge over HTTP yourself? execute_task no longer needs a "
        "task_id: the bridge assigns one, and refuses one already in use.",
    ),
}


def _collect(since=None, until=None):
    """Announcements for versions in (since, until], oldest first.

    An unparsable or missing boundary is ignored (no bound on that side).
    Returns a list of (version, notes) tuples.
    """
    since_parsed = _parse_version(since) if since else None
    until_parsed = _parse_version(until) if until else None

    entries = []
    for version, notes in ANNOUNCEMENTS.items():
        parsed = _parse_version(version)
        if parsed is None:
            continue
        if since_parsed is not None and parsed <= since_parsed:
            continue
        if until_parsed is not None and parsed > until_parsed:
            continue
        entries.append((parsed, version, tuple(notes)))
    entries.sort()
    return [(version, notes) for _parsed, version, notes in entries]


def whats_new(since=None, until=None):
    """Print release highlights for versions in (since, until].

    With no arguments, prints every announcement the installed package
    carries. Call it from the product console as
    `itasca_mcp_bridge.whats_new()`.
    """
    entries = _collect(since, until)
    if not entries:
        return
    print("What's new:")
    for version, notes in entries:
        print("  {}:".format(version))
        for note in notes:
            print("    - {}".format(note))
    print("")
