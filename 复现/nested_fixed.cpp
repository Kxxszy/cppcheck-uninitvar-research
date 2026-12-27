// 对照小组案例 cases/extra/nested.cpp，只在内层判断为假时补一次写入。
// 保持外层条件不变，以便单独检验 a 为真且 b 为假的路径。
int nested(bool a, bool b) {
    int x;
    if (a) {
        if (b)
            x = 1;
        else
            x = 0;
    } else {
        x = 2;
    }
    return x;
}
