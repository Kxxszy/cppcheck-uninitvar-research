int direct_read() {
    int x;
    return x;  // 声明后直接读取。
}

int assigned_first() {
    int x;
    x = 10;
    return x;  // 纯写入覆盖声明时的状态。
}

int one_branch(bool flag) {
    int x;
    if (flag) {
        x = 10;
    }
    return x;  // flag 为 false 时，x 未初始化。
}

int both_branches(bool flag) {
    int x;
    if (flag) {
        x = 10;
    } else {
        x = 20;
    }
    return x;  // 两条路径均完成赋值。
}
