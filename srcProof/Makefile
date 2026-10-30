# Build every Coq file under srcProof with the installed Rocq (coqc 9.x).
# Usage: make -C srcProof        (build)   make -C srcProof check  (build + axiom audit)
# Coq sources only: reproducer directories hold Verilog .v files.
VFILES := $(shell find . -name '*.v' -not -path '*/repro/*' -not -path './Differential/*' | sort)

all: Makefile.coq
	$(MAKE) -f Makefile.coq

Makefile.coq: _CoqProject $(VFILES)
	coq_makefile -f _CoqProject $(VFILES) -o Makefile.coq

check: all
	@! grep -rn --include='*.v' -E '(Admitted\.|^\s*(Axiom|Parameter|Conjecture) )' . \
	  || (echo 'srcProof: unproved or assumed statements above' && exit 1)
	@./audit.sh
	@echo 'srcProof: all files build, no Admitted/Axiom, every theorem closed'

clean:
	@if [ -f Makefile.coq ]; then $(MAKE) -f Makefile.coq cleanall; fi
	rm -f Makefile.coq Makefile.coq.conf .Makefile.coq.d

.PHONY: all check clean
