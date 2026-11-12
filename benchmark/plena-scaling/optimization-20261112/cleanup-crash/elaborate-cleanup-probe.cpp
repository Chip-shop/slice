#include "frontend/ElaboratedDesign.h"
#include <iostream>
int main(int argc, char** argv) {
    if (argc < 3) return 2;
    veval::frontend::ElaborateOptions options;
    options.top = argv[1]; options.verbosity = 0;
    for (int i = 2; i < argc; ++i) options.files.push_back(argv[i]);
    {
        auto design = veval::frontend::ElaboratedDesign::elaborate(options);
        std::cerr << "ELABORATION COMPLETE; entering normal destructor\n";
    }
    std::cerr << "DESTRUCTION COMPLETE\n";
    return 0;
}
