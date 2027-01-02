#include "burd-lib/stub.h"

namespace burd
{
int Add(int a, int b)
{
    if (a == 0)
    {
        return b;
    }

    return a + b;
}
}
