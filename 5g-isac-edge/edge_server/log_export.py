"""CSV download with bounded memory and a fixed archive cutoff."""
import csv
from datetime import datetime, timezone
import io

from edge_server.database import iter_track_observations


def iso_timestamp(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def stream_logs_csv(metrics, frame_id, isac_enabled, session_id, tracker_generation, events, last_track_id):
    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer)

    def take_chunk():
        value = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        return value

    writer.writerow(['SECTION', 'TIMESTAMP', 'FRAME_OR_AGV', 'TYPE_OR_TRACK_ID', 'ISAC_ENABLED',
                     'RANGE_OR_DIST_M', 'VEL_OR_TTC', 'SNR_OR_DETAIL', 'SESSION_ID',
                     'TRACKER_GENERATION', 'STATE_AGE_S', 'MEASUREMENT_AGE_S'])
    yield '\ufeff'+take_chunk()
    detail = (f"det={metrics['isac_on_detections']};miss={metrics['isac_off_blind_misses']};"
              f"reroute={metrics['reroutes_triggered']};avoided={metrics['collisions_avoided']};"
              f"latency_ms={metrics['avg_reaction_ms']}")
    writer.writerow(['KPI_SUMMARY', datetime.now(timezone.utc).isoformat(),
                     f'FRAME_{frame_id}' if frame_id is not None else '', 'ALL', str(isac_enabled).lower(),
                     metrics['max_detect_range_m'], metrics['avg_warning_ttc_s'], detail,
                     session_id, tracker_generation, '', ''])
    for event in events:
        writer.writerow(['SAFETY_EVENT', iso_timestamp(event['timestamp']), event['agv_id'],
                         event['event_type'], str(bool(event['isac_enabled'])).lower(),
                         event['distance_m'], event['ttc_s'], event['detail'], '', '', '', ''])
    yield take_chunk()
    for count, track in enumerate(iter_track_observations(last_track_id), 1):
        status = 'CONFIRMED' if track['confirmed'] else 'TENTATIVE'
        writer.writerow(['GNN_TRACK', iso_timestamp(track['source_timestamp']),
                         f"FRAME_{track['frame_id']}" if track['frame_id'] is not None else '',
                         f"Track#{track['track_id']}({status})", str(bool(track['isac_enabled'])).lower(),
                         track['range_m'], track['velocity_mps'], f"{track['snr_db']}dB",
                         track['session_id'], track['tracker_generation'],
                         track['age_s'], track['measurement_age_s']])
        if count % 1000 == 0:
            yield take_chunk()
    if buffer.tell():
        yield take_chunk()
