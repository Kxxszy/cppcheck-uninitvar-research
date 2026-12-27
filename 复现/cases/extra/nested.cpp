int nested(bool a, bool b) {
    int x;
    if (a) {
        if (b)
            x = 1;
    } else {
        x = 2;
    }
    return x;
}
// a 为真且 b 为假时没有赋值，观察诊断 ID 是否切换到旧检查器。
