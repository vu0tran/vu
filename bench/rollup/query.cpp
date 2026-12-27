// simdjson On Demand, with views valid until the parser's next iteration.
#include <simdjson.h>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <string_view>
#include <unordered_map>
#include <vector>

using Clock = std::chrono::steady_clock;
using Name = std::string_view;
using Result = std::pair<Name, int64_t>;

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    const bool grouped = Name(argv[2]) == "group";
    simdjson::ondemand::parser parser;
    for (int i = 0; i < std::stoi(argv[3]); ++i) {
        const auto start = Clock::now();
        auto json = simdjson::padded_string::load(argv[1]).value();
        auto doc = parser.iterate(json);
        std::vector<Result> result;
        if (grouped) {
            std::unordered_map<Name, int64_t> totals;
            for (auto row : doc.get_array()) {
                auto obj = row.get_object().value();
                auto key = obj.find_field("service").get_string().value();
                totals[key] += obj.find_field("bytes").get_int64().value();
            }
            result.assign(totals.begin(), totals.end());
            auto n = std::min<size_t>(20, result.size());
            std::partial_sort(result.begin(), result.begin() + n, result.end(),
                              [](auto a, auto b) { return a.second > b.second; });
            result.resize(n);
        } else {
            int64_t total = 0;
            for (auto row : doc.get_array())
                total += row.get_object().find_field("bytes").get_int64().value();
            result.emplace_back("all", total);
        }
        std::cout << std::chrono::duration<double>(Clock::now() - start).count() << '\n';
        for (auto [name, value] : result) std::cout << value << ' ' << name << '\n';
    }
}
