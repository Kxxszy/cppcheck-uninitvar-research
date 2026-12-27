int early_return(bool flag) {
    int x;
    if (!flag)
        return 0;
    x = 1;
    return x;
}
// 未赋值的路径提前返回，不会读取 x。
