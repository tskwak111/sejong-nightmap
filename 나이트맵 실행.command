#!/bin/zsh
task_directory="${0:A:h}"
cd -- "$task_directory"
python3 simulator/serve.py --open
