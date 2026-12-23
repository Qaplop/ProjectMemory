# DEV environment notes

Facts about the development machine and tooling that explain odd behaviour. No real host names or
paths ([AGENTS.md](../AGENTS.md) Rule 3).

## Shell heredocs

A heredoc can mangle backslash escapes even when quoted (seen in Git Bash on Windows). Write
scripts containing backslashes or triple quotes to a file and run that; after byte-level edits,
scan for control bytes.

## Assistant editor extensions

An extension may attach the focused file to the chat context, bypassing ignore and deny rules.
Never leave `.env` or another credential file focused while an assistant chat is open.

## This project's machines

{Known hardware or tooling faults, and how to tell them from code bugs.}

{DEV data: a copy or a live process? Where features are really tested.}
