// Parse/typecheck generated products without linking an embedded model checker.
#include <ebmc/ebmc_error.h>
#include <ebmc/ebmc_properties.h>
#include <ebmc/transition_system.h>
#include <langapi/language_util.h>
#include <langapi/mode.h>
#include <util/cmdline.h>
#include <util/config.h>
#include <util/namespace.h>
#include <util/ui_message.h>
#include <verilog/verilog_ebmc_language.h>
#include <verilog/verilog_language.h>
#include <iostream>

int main(int argc, const char **argv) {
    try {
        cmdlinet args;
        if (args.parse(argc, argv, "(top):(show-modules)(show-properties)(systemverilog)I:D:"))
            return 2;
        register_language(new_verilog_language);
        config.set(args);
        ui_message_handlert handler(args, "test_parse_verilog");
        handler.set_verbosity(1);
        verilog_ebmc_languaget frontend(args, handler);
        auto design = frontend.transition_system();
        if (design && args.isset("show-properties")) {
            auto properties = ebmc_propertiest::from_transition_system(*design, handler);
            namespacet ns(design->symbol_table);
            for (const auto &p : properties.properties)
                std::cout << p.identifier << ": "
                          << from_expr(ns, p.identifier, p.original_expr) << '\n';
        }
        return 0;
    } catch (const ebmc_errort &e) { std::cerr << e.what() << '\n'; }
      catch (const std::exception &e) { std::cerr << e.what() << '\n'; }
      catch (const std::string &e) { std::cerr << e << '\n'; }
      catch (const char *e) { std::cerr << e << '\n'; }
      catch (int) {}
    return 1;
}
