# The Python simulator needs no native compilation or third-party packages.
# `make build` checks the interpreter and compiles sources to Python bytecode.
PYTHON ?= python3
RESOURCES ?= data/resources.csv
TRACE ?= data/requests_mixed.csv
POLICY ?= CUSTOM
CAPACITY_BYTES ?= 5242880
HIT_LATENCY_MS ?= 5

.PHONY: help all build run test validate workloads experiments figures

help:
	@echo "make build       Check Python 3.9+ and compile the simulator/scripts"
	@echo "make run         Run CUSTOM on mixed at 5 MiB; variables can override this"
	@echo "make test        Run the 41 unit tests"
	@echo "make validate    Compare all 450 supplied reference fields"
	@echo "make workloads   Regenerate the five workload CSV tables"
	@echo "make experiments Regenerate the 72-configuration results and diagnostic"
	@echo "make figures     Regenerate all graphs; requires requirements-analysis.txt"
	@echo "See HOWTO.md for input schemas, parameters, installation, and examples."

all: build

build:
	"$(PYTHON)" -c "import sys; assert sys.version_info >= (3, 9), 'Python 3.9 or newer is required'; print('Python version OK:', sys.version.split()[0])"
	"$(PYTHON)" -m compileall -q webcache validate_reference.py analyze_workloads.py run_experiments.py plot_experiments.py diagnose_capacity.py

run:
	"$(PYTHON)" -m webcache --resources "$(RESOURCES)" --trace "$(TRACE)" --policy "$(POLICY)" --capacity-bytes "$(CAPACITY_BYTES)" --hit-latency-ms "$(HIT_LATENCY_MS)"

test:
	"$(PYTHON)" -m unittest discover -s tests -v

validate:
	"$(PYTHON)" validate_reference.py

workloads:
	"$(PYTHON)" analyze_workloads.py --no-plots

experiments:
	"$(PYTHON)" run_experiments.py
	"$(PYTHON)" diagnose_capacity.py

figures:
	"$(PYTHON)" analyze_workloads.py
	"$(PYTHON)" plot_experiments.py
