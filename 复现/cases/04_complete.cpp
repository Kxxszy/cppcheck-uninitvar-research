int example(bool flag) {
    int x;
    if (flag) {
        x = 10;
    } else {
        x = 0;  // 补上 flag 为假时的赋值。
    }
    return x;
}
