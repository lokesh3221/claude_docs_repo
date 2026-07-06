import { useMutation } from '@tanstack/react-query';
import axiosInstance from '@/network/axiosInstance';
import { getEnv } from '@/config/env';

export const useClassifyTicket = ({ getIdToken }) => {
  return useMutation({
    mutationFn: async (description) => {
      const token = await getIdToken();
      // The REST API now uses a Cognito User Pool authorizer, which reads the
      // JWT from the `Authorization` header (not a query-string token).
      const { data } = await axiosInstance.post(
        getEnv().VITE_TICKET_API_URL,
        { description },
        { headers: token ? { Authorization: token } : {} },
      );
      return data;
    },
  });
}
