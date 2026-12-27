// 将嵌套判断按路径展开。只有 a 为真且 b 为假时跳过全部赋值。
int flat(bool a, bool b) {
    int x;
    if (!a)
        x = 2;
    else if (b)
        x = 1;
    return x;
}
