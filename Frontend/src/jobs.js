import axios from 'axios';
import { API, authHeaders } from './api';
const CHECK_EVERY = 3000;

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export const waitForJob = async (response) => {
  let job = response.data;
  while (job.status === "running") {
    await wait(CHECK_EVERY);
    const next = await axios.get(`${API}/jobs/${job.job_id}`, authHeaders());
    job = next.data;
  }
  if (job.status === "failed") {
    throw { response: { status: 400, data: { detail: job.error } } };
  }
  return { data: job.result };
};
