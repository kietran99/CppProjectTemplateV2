#include "burd-lib/stub.h"

int main()
{
    auto c = burd::Add(1, 2);
    return c == 3 ? 0 : 1;
}
