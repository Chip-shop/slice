# veval's own code. Links against the vendored EBMC/CBMC libraries but lives
# outside third_party/, so the boundary between this project and the code it
# builds on stays visible.

HW_CBMC  = ../third_party/hw-cbmc
EBMC_SRC = $(HW_CBMC)/src
CBMC_SRC = $(HW_CBMC)/lib/cbmc/src
MINISAT  = $(HW_CBMC)/lib/cbmc/minisat-2.2.1

CXX      ?= g++
CXXFLAGS ?= -std=c++17 -O2 -Wall
INCLUDES  = -I . -I $(EBMC_SRC) -I $(CBMC_SRC) -I $(MINISAT)
DEFINES   = -DHAVE_MINISAT2 -DLOCAL_IREP_IDS='<hw_cbmc_irep_ids.h>'

SRC = \
  main.cpp \
  Config.cpp \
  automaton/BuechiMonitor.cpp \
  frontend/ElaboratedDesign.cpp \
  transport/ConnectionMap.cpp \
  transport/PropertyTransport.cpp \
  prove/MonitorProof.cpp

OBJ = $(SRC:.cpp=.o)

# The parts of EBMC we reuse: everything except its own entry point.
EBMC_OBJ = $(filter-out $(EBMC_SRC)/ebmc/main.o, \
             $(wildcard $(EBMC_SRC)/ebmc/*.o) \
             $(wildcard $(EBMC_SRC)/ebmc/cegar/*.o))

LIBS = \
  $(EBMC_SRC)/temporal-logic/temporal-logic.a \
  $(EBMC_SRC)/trans-netlist/trans-netlist.a \
  $(EBMC_SRC)/trans-word-level/trans-word-level.a \
  $(EBMC_SRC)/aiger/aiger.a \
  $(EBMC_SRC)/btor/btor.a \
  $(EBMC_SRC)/smvlang/smvlang.a \
  $(EBMC_SRC)/verilog/verilog.a \
  $(EBMC_SRC)/vhdl/vhdl.a \
  $(EBMC_SRC)/new-ic3/new-ic3.a \
  $(EBMC_SRC)/ic3/libic3.a \
  $(EBMC_SRC)/ic3/minisat/build/release/lib/libminisat.a \
  $(CBMC_SRC)/solvers/solvers.a \
  $(CBMC_SRC)/langapi/langapi.a \
  $(CBMC_SRC)/goto-programs/xml_expr.o \
  $(CBMC_SRC)/util/util.a \
  $(CBMC_SRC)/big-int/big-int.a

# One executable per test, colocated with the code it tests.
TESTS = transport/test_connection_map transport/test_property_transport \
        prove/test_monitor_proof

LIB_OBJ = $(filter-out main.o, $(OBJ))

all: veval

veval: $(OBJ)
	$(CXX) -o $@ -Wl,--start-group $(OBJ) $(EBMC_OBJ) $(LIBS) -Wl,--end-group

$(TESTS): %: %.o $(LIB_OBJ)
	$(CXX) -o $@ -Wl,--start-group $< $(LIB_OBJ) $(EBMC_OBJ) $(LIBS) \
	  -Wl,--end-group

tests: $(TESTS)

check: $(TESTS)
	@rc=0; for t in $(TESTS); do echo "== $$t"; ./$$t || rc=1; done; exit $$rc

%.o: %.cpp
	$(CXX) -c $(CXXFLAGS) $(INCLUDES) $(DEFINES) -o $@ $<

clean:
	rm -f $(OBJ) $(addsuffix .o, $(TESTS)) $(TESTS) veval

.PHONY: all tests check clean
