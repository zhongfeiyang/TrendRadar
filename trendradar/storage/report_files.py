from datetime import date
from shutil import rmtree

from .base import NewsData


class ReportFiles:
    def save_txt_snapshot(self, data: NewsData) -> str | None:
        """
        保存 TXT 快照

        新结构：output/txt/{date}/{time}.txt

        Args:
            data: 新闻数据

        Returns:
            保存的文件路径
        """
        if not self.enable_txt:
            return None

        try:
            date_folder = self._format_date_folder(data.date)
            txt_dir = self.data_dir / "txt" / date_folder
            txt_dir.mkdir(parents=True, exist_ok=True)

            file_path = txt_dir / f"{data.crawl_time}.txt"

            with open(file_path, "w", encoding="utf-8") as f:
                for source_id, news_list in data.items.items():
                    source_name = data.id_to_name.get(source_id, source_id)

                    # 写入来源标题
                    if source_name and source_name != source_id:
                        f.write(f"{source_id} | {source_name}\n")
                    else:
                        f.write(f"{source_id}\n")

                    # 按排名排序
                    sorted_news = sorted(news_list, key=lambda x: x.rank)

                    for item in sorted_news:
                        line = f"{item.rank}. {item.title}"
                        if item.url:
                            line += f" [URL:{item.url}]"
                        if item.mobile_url:
                            line += f" [MOBILE:{item.mobile_url}]"
                        f.write(line + "\n")

                    f.write("\n")

                # 写入失败的来源
                if data.failed_ids:
                    f.write("==== 以下ID请求失败 ====\n")
                    f.writelines(f"{failed_id}\n" for failed_id in data.failed_ids)

            print(f"[本地存储] TXT 快照已保存: {file_path}")
            return str(file_path)

        except OSError as e:
            print(f"[本地存储] 保存 TXT 快照失败: {e}")
            return None

    def save_html_report(self, html_content: str, filename: str) -> str | None:
        """
        保存 HTML 报告

        新结构：output/html/{date}/{filename}

        Args:
            html_content: HTML 内容
            filename: 文件名

        Returns:
            保存的文件路径
        """
        if not self.enable_html:
            return None

        try:
            date_folder = self._format_date_folder()
            html_dir = self.data_dir / "html" / date_folder
            html_dir.mkdir(parents=True, exist_ok=True)

            file_path = html_dir / filename

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(html_content)

            print(f"[本地存储] HTML 报告已保存: {file_path}")
            return str(file_path)

        except OSError as e:
            print(f"[本地存储] 保存 HTML 报告失败: {e}")
            return None

    def prune_report_files(self, cutoff):
        removed = 0
        for category in ("txt", "html"):
            root = self.data_dir / category
            if not root.is_dir() or root.is_symlink():
                continue
            for path in root.iterdir():
                if (
                    not path.is_dir()
                    or path.is_symlink()
                    or path.resolve().parent != root.resolve()
                ):
                    continue
                try:
                    day = date.fromisoformat(path.name)
                except ValueError:
                    continue
                if day.isoformat() == path.name and day < cutoff:
                    rmtree(path)
                    removed += 1
        return removed
