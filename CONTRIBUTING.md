# Contributing

Thanks for helping mobile servicing shops keep cleaner job cards.

1. Fork the repo and create a branch.
2. Keep the tool offline and dependency-free (Python standard library only).
3. Add a test for every new flag or rule in `tests/`.
4. Run `python -m pytest tests -q` before opening a pull request.
5. Never commit real customer names, phone numbers, or IMEIs — sample data
   must be obviously fictional, and reports must keep masking identifiers.
