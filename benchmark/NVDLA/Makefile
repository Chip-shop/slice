ROOT := $(abspath ../..)
STUDY ?= $(ROOT)/experiment/nvdla-20261029

.PHONY: fetch netlist check check-spec prepare
fetch:
	./rtl/fetch.sh "$(STUDY)"
netlist:
	./rtl/netlist.sh "$(STUDY)"
check:
	./rtl/check_compat.sh "$(STUDY)"
	./rtl/check_clocks.sh "$(STUDY)"
prepare:
	./run.sh prepare "$(STUDY)"
check-spec:
	./run.sh check-spec "$(ROOT)/experiment/nvdla-200-20261030"
