// SPDX-License-Identifier: AGPL-3.0-or-later
import java.lang.reflect.Field;
import org.luckypray.dexkit.wrap.DexField;
import org.luckypray.dexkit.wrap.ISerializable;

// 用真实的 DexKit 与 Kotlin 标准库运行。换版后仍需能直接读取两个私有实例字段。
public final class DownloadFieldAccess {
    private static Object read(Object owner, String name, boolean cached) throws ReflectiveOperationException {
        Class<?> type = owner.getClass();
        Field raw = type.getDeclaredField(name);
        if (raw.canAccess(owner)) throw new AssertionError("样本字段必须为私有");
        DexField wrapper = new DexField(raw);
        Field field = cached
            ? ((DexField) ISerializable.deserialize(wrapper.serialize())).getFieldInstance(type.getClassLoader())
            : wrapper.getFieldInstance(type.getClassLoader(), false);
        if (!field.equals(raw) || !field.canAccess(owner)) {
            throw new AssertionError("字段不匹配或不可读，请复核 DexKit 的解析行为");
        }
        return field.get(owner);
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        DownloadTask task = new DownloadTask();
        DownloadPage page = new DownloadPage(task);
        for (boolean cached : new boolean[] {false, true}) {
            if (read(page, "task", cached) != task || !"https://example.invalid/file".equals(read(task, "url", cached))) {
                throw new AssertionError("绑定任务或下载地址有误");
            }
        }
        System.out.println("两个私有实例字段直接解析与序列化读回均通过");
    }
}

final class DownloadTask {
    private final String url = "https://example.invalid/file";
}

final class DownloadPage {
    private final DownloadTask task;

    DownloadPage(DownloadTask task) {
        this.task = task;
    }
}