int reverse(bool flag) {
    int x;
    if (!flag) {
        x = 1;
    }
    return x;
}
// 条件改为 !flag，观察可能未初始化的路径。
