// a 为假时直接返回 2，余下路径只需判断 b。
int ret(bool a, bool b) {
    if (!a)
        return 2;
    int x;
    if (b)
        x = 1;
    return x;
}
