// Minimal dynamic loader/libc check, without SDL dependencies.
#include <cstdio>
int main() {
    return std::puts("Y2slay baseline libc probe OK") < 0 ? 1 : 0;
}
