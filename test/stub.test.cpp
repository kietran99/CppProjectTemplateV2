#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include "doctest/doctest.h"

#include "burd-lib/stub.h"

#include <limits>

TEST_CASE("Add returns the sum")
{
    CHECK(burd::Add(1, 3) == 4);
    CHECK(burd::Add(2, 3) == 5);
}

TEST_CASE("Add overflows an int")
{
    // Planted bug, never merge. No CHECK: C++ promises no result for a signed overflow.
    burd::Add(std::numeric_limits<int>::max(), 1);
}
