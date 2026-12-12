# Contributing to this repository <!-- omit in toc -->

## Getting started <!-- omit in toc -->

Before you begin:
 - Ensure you are using Python 3.8+
 - Check out the [existing issues](https://github.com/gpodder/gpodder/issues)

Contributions are made to this repo via Issues and Pull Requests (PRs). Make
sure to search for existing Issues and PRs before creating your own.

We are strongly against any form of automated code generation,
and will reject contributions obviously created with such tooling.

How you arrive at your solution and what tools you use
is up to you, however contributions must:

 - be easy to review for humans
 - not make the codebase harder to maintain
 - be created, discussed and owned by humans
 - not be contaminated by tooling

To clarify what we mean with "contaminated by tooling":

 - LLM `Co-authored-by` tags
 - Vim modelines, Emacs file-variables (`-*-`), `.vscode`, etc
 - Editor misconfigurations (whitespace at end of line, "no newline at end of file", etc..)
 - Unnecessarily verbose comments likely inserted by automated tooling
 - Anything else that a reasonable human being wouldn't do when writing code by hand

## Getting the code and setting up the project

 1. Fork this project
 2. Clone the repository to your machine
 3. Create a separate branch to get started, e.g. for feature
    `feat/branch-name-here` or fix `fix/fix-name-goes-here`
 4. Make sure to create a new virtual environment and activate it:
    ```shell
    python3 -m venv venv source activate venv/bin/activate
    ```
 5. Install dependencies: [Run from Git](
    https://gpodder.github.io/docs/run-from-git.html)
 6. Start the program with debug mode: `./bin/gpodder -v`
 7. Make the changes, commit in a branch and push the branch to your fork and
    then submit a Pull Request.

## Linting

To ensure code quality, we recommend you to run the linter before pushing the
changes to your repo. In order to do so ensure the necessary packages are
installed by executing:

```shell
pip3 install flake8 pytest-cov pycodestyle isort requests pytest pytest-httpserver
```

Execute the linter in the root directory (Linux only): `make lint unittest`. On
Windows execute: `pycodestyle share src/gpodder tools bin/* *.py`
