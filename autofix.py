name: AutoFix

on:
  push:
    branches: [main]
    paths:
      - bot.py
      - index.html
      - amvera.yml
      - autofix.py
  workflow_dispatch:

permissions:
  contents: write

jobs:
  fix:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: python autofix.py
      - run: |
          rm -f *.bak
          if [ -n "$(git status --porcelain)" ]; then
            git config user.name "github-actions[bot]"
            git config user.email "github-actions[bot]@https://github.com"
            git add bot.py index.html amvera.yml
            git commit -m "autofix: apply fixes"
            git push
          fi
