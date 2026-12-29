# Include after the repository Makefile; use a separate OBJ directory per title.
OWNER_BOOTSTRAP = $(call objs,tools/acm/owner-setup/owner-tgp-bootstrap.cpp $(MACHINE) $(HOST) $(CORE) $(GEN_NONE) $(M68000) $(MODEL1_AUDIO)) $(SLJIT_OBJ)

$(BIN)/owner-tgp-bootstrap.exe: $(OWNER_BOOTSTRAP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) $^ -o $@ $(LDLIBS)
