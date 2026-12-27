int example(bool flag) {
    int x;
    if (flag) {
        x = 10;
    }
    return x;  // flag 为假时，x 仍未初始化。
}
