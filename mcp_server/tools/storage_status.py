from trendradar.storage.postgres import KINDS, PostgresStorageBackend


class StorageTools:
    def list_available_dates(self):
        store = PostgresStorageBackend()
        result = {}
        combined = set()
        for kind in KINDS:
            dates = sorted(store.available_dates(kind), reverse=True)
            combined.update(dates)
            result[kind] = {"dates": dates, "count": len(dates)}
        dates = sorted(combined, reverse=True)
        result.update(
            dates=dates,
            count=len(dates),
            earliest=min(dates, default=None),
            latest=max(dates, default=None),
        )
        return {"success": True, "data": {"postgres": result}}

    def get_storage_status(self):
        return self.list_available_dates()
