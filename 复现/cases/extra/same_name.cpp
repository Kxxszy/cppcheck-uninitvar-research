int same_name(bool outer, bool flag) {
    int x = 5;
    if (outer) {
        int x;
        if (flag)
            x = 1;
        return x;
    }
    return x;
}
// 若出现声明提示，应指向第 4 行的内层 x，而非第 2 行的外层 x。
