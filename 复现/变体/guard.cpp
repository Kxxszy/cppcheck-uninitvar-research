// 将两个赋值合并到一个分支内。未赋值的路径仍由 a 和 b 共同决定。
int guard(bool a, bool b) {
    int x;
    if (!a || b) {
        x = a ? 1 : 2;
    }
    return x;
}
