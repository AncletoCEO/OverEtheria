#include "i18n.hpp"

#include <cstdio>
#include <cstring>
#include <initializer_list>

int main() {
    using namespace oe::i18n;
    int failures = 0;

    for (int i = 0; i < static_cast<int>(Key::Count); ++i) {
        const auto key = static_cast<Key>(i);
        for (Lang lang : {Lang::En, Lang::Es}) {
            set_language(lang);
            const char *text = tr(key);
            if (text == nullptr || text[0] == '\0') {
                std::fprintf(stderr, "key %d has no text in %s\n", i, language_code(lang));
                ++failures;
            }
        }
    }

    set_language(Lang::Es);
    if (std::strcmp(language_code(language()), "es") != 0) {
        std::fprintf(stderr, "language_code(Es) is not \"es\"\n");
        ++failures;
    }
    set_language(Lang::En);
    if (std::strcmp(language_code(language()), "en") != 0) {
        std::fprintf(stderr, "language_code(En) is not \"en\"\n");
        ++failures;
    }

    struct Case {
        const char *text;
        Lang expected;
    };
    const Case cases[] = {
        {"es-AR", Lang::Es}, {"es_ES.UTF-8", Lang::Es}, {"ES", Lang::Es}, {"en-US", Lang::En},
        {"en", Lang::En},    {"xx", Lang::En},           {"", Lang::En},   {"fr-FR", Lang::En},
    };
    for (const Case &item : cases) {
        if (parse_language(item.text) != item.expected) {
            std::fprintf(stderr, "parse_language(\"%s\") returned %s\n", item.text,
                         language_code(parse_language(item.text)));
            ++failures;
        }
    }

    if (failures == 0) std::printf("i18n catalog ok (%d keys)\n", static_cast<int>(Key::Count));
    return failures == 0 ? 0 : 1;
}
