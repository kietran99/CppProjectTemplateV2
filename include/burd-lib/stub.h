#pragma once

namespace burd
{
#if defined(BURD_LIB_HEADER_ONLY)
inline int Add(int a, int b)
{
    // Planted bug, never merge: index 2 is one past the end of a two-element array.
    const int* values = new int[2]{a, b};
    [[maybe_unused]] const int past_the_end = values[2];
    delete[] values;
    return a + b;
}
#else
int Add(int a, int b);
#endif
}
