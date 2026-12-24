// Copyright (c) 2026 The kirimasim-regress Authors
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

// Twelve cycles of random pushes and pops, checked against a queue. The seed of the run decides them.
module tb;
  logic clk = 0, rst = 1, push = 0, pop = 0, full, empty;
  logic [7:0] din = 0, dout, expected [$];
  logic [2:0] count;
  int pushes;  // how many of four cycles push, on average

  fifo dut (.*);
  always #5 clk = !clk;

  covergroup use_of_fifo @(posedge clk);
    level:   coverpoint count { bins empty = {0}; bins some[] = {[1:3]}; bins full = {4}; }
    request: coverpoint {push, pop};
    refused: coverpoint push iff (full) { bins push_when_full = {1}; }
  endgroup
  use_of_fifo use_of_fifo_seen = new;

  c_full_then_read: cover property (@(posedge clk) disable iff (rst) full ##1 count == 3);

  initial begin
    pushes = $urandom_range(1, 3);
    @(negedge clk) rst = 0;
    repeat (12) begin
      push = $urandom_range(0, 3) < pushes;
      pop  = $urandom_range(0, 3) >= pushes;
      din  = $urandom;
      #1;
      if (pop && !empty) begin
        if (dout !== expected[0]) $error("read %h and expected %h", dout, expected[0]);
        void'(expected.pop_front());
      end
      if (push && !full) expected.push_back(din);
      @(negedge clk);
    end
    $finish;
  end
endmodule
