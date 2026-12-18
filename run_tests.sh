#!/bin/sh
# DATELEDGER one-command test run (same command the README documents).
exec python3 -m unittest discover -s tests -t . -v
